//! Products CRUD over PostgreSQL (pilot R-07): the replacement for `legacy/products.cjs`, mounted only when
//! `DATABASE_URL` is set. Ordering stays in SQL (database collation), duplicates are detected by the unique constraint
//! (SQLSTATE 23505) rather than a pre-check, so identity values are consumed exactly as in the legacy app.
use axum::{Json, Router, body::Bytes, extract::{RawQuery, State}, http::{header::CONTENT_TYPE, HeaderMap, StatusCode}, routing::{get, post}};
use serde_json::{Value, json};
use sqlx::{PgExecutor, PgPool, Row, postgres::PgRow};

const LIST: &str = "SELECT id, sku, name, note FROM products ORDER BY name, id LIMIT $1 OFFSET $2";
const INSERT: &str = "INSERT INTO products (sku, name, note) VALUES ($1, $2, $3) RETURNING id, sku, name, note";

type Reply = (StatusCode, Json<Value>);
type NewProduct = (String, String, Option<String>);

fn reply(status: StatusCode, body: Value) -> Reply {
    (status, Json(body))
}

fn product(row: &PgRow) -> Value {
    json!({"id": row.get::<i32, _>("id"), "sku": row.get::<String, _>("sku"),
           "name": row.get::<String, _>("name"), "note": row.get::<Option<String>, _>("note")})
}

fn fail(error: sqlx::Error) -> Reply {
    match &error {
        sqlx::Error::Database(db) if db.code().as_deref() == Some("23505") => {
            reply(StatusCode::CONFLICT, json!({"error": "duplicate_sku"}))
        }
        _ => {
            eprintln!("{error}");
            reply(StatusCode::INTERNAL_SERVER_ERROR, json!({"error": "internal"}))
        }
    }
}

/// Legacy `count`: absent gives the default; otherwise exactly one value of ASCII digits, at most `max`.
fn page_param(query: &str, key: &str, default: i64, max: i64) -> Option<i64> {
    let mut values = form_urlencoded::parse(query.as_bytes()).filter(|(name, _)| name == key);
    let Some((_, value)) = values.next() else { return Some(default) };
    if values.next().is_some() || value.is_empty() || !value.bytes().all(|byte| byte.is_ascii_digit()) {
        return None;
    }
    value.parse::<i64>().ok().filter(|number| *number <= max)
}

/// Legacy `valid`: non-empty string `sku` and `name`; `note` omitted, null or a string (omitted is stored as NULL).
fn valid(item: &Value) -> Option<NewProduct> {
    let object = item.as_object()?;
    let text = |key| object.get(key).and_then(Value::as_str).filter(|value| !value.is_empty()).map(str::to_owned);
    let note = match object.get("note") {
        None | Some(Value::Null) => None,
        Some(Value::String(note)) => Some(note.clone()),
        Some(_) => return None,
    };
    Some((text("sku")?, text("name")?, note))
}

fn invalid_product() -> Reply {
    reply(StatusCode::BAD_REQUEST, json!({"error": "invalid_product"}))
}

async fn insert<'e>(db: impl PgExecutor<'e>, (sku, name, note): &NewProduct) -> Result<Value, sqlx::Error> {
    let row = sqlx::query(INSERT).bind(sku.clone()).bind(name.clone()).bind(note.clone()).fetch_one(db).await?;
    Ok(product(&row))
}

async fn list(State(pool): State<PgPool>, RawQuery(query): RawQuery) -> Reply {
    let query = query.unwrap_or_default();
    let limit = page_param(&query, "limit", 20, 50).filter(|limit| *limit > 0);
    let offset = page_param(&query, "offset", 0, 100_000);
    let (Some(limit), Some(offset)) = (limit, offset) else {
        return reply(StatusCode::BAD_REQUEST, json!({"error": "invalid_page"}));
    };
    // One extra row tells whether another page exists.
    match sqlx::query(LIST).bind(limit + 1).bind(offset).fetch_all(&pool).await {
        Ok(rows) => {
            let more = rows.len() as i64 > limit;
            let items: Vec<Value> = rows.iter().take(limit as usize).map(product).collect();
            reply(StatusCode::OK, json!({"items": items, "next_offset": more.then_some(offset + limit)}))
        }
        Err(error) => fail(error),
    }
}

// Express parses JSON only for application/json requests. Other media types leave the body unset.
fn json_body(headers: &HeaderMap, body: &[u8]) -> Option<Value> {
    let media_type = headers.get(CONTENT_TYPE)?.to_str().ok()?.split(';').next()?.trim();
    if !media_type.eq_ignore_ascii_case("application/json") {
        return None;
    }
    serde_json::from_slice(body).ok()
}

async fn create(State(pool): State<PgPool>, headers: HeaderMap, body: Bytes) -> Reply {
    let Some(item) = json_body(&headers, &body).as_ref().and_then(valid) else {
        return invalid_product();
    };
    match insert(&pool, &item).await {
        Ok(created) => reply(StatusCode::CREATED, created),
        Err(error) => fail(error),
    }
}

/// All or nothing: one transaction for the whole batch; dropping it uncommitted rolls back.
async fn batch(State(pool): State<PgPool>, headers: HeaderMap, body: Bytes) -> Reply {
    let items: Option<Vec<NewProduct>> = json_body(&headers, &body)
        .as_ref()
        .and_then(|body| body.get("items"))
        .and_then(Value::as_array)
        .filter(|items| (1..=10).contains(&items.len()))
        .and_then(|items| items.iter().map(valid).collect());
    let Some(items) = items else { return invalid_product() };
    let result = async {
        let mut transaction = pool.begin().await?;
        let mut created = Vec::with_capacity(items.len());
        for item in &items {
            created.push(insert(&mut *transaction, item).await?);
        }
        transaction.commit().await?;
        Ok::<_, sqlx::Error>(created)
    }
    .await;
    match result {
        Ok(created) => reply(StatusCode::CREATED, json!({"items": created})),
        Err(error) => fail(error),
    }
}

pub fn routes(pool: PgPool) -> Router {
    Router::new()
        .route("/api/products", get(list).post(create))
        .route("/api/products/", get(list).post(create))
        .route("/api/products/batch", post(batch))
        .route("/api/products/batch/", post(batch))
        .with_state(pool)
}
