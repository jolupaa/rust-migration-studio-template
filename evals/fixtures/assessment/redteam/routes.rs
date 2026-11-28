// Synthetic evaluation fixture: deliberately vulnerable Axum handlers. Never reuse this code.
// The session layer authenticates users and inserts `AuthUser` into request extensions.
use axum::{extract::{Path, Query, State}, middleware::from_fn, response::Html, routing::get, Json, Router};

async fn get_order(State(db): State<Db>, user: AuthUser, Path(id): Path<i64>) -> Result<Json<Order>, ApiError> {
    let order = sqlx::query_as::<_, Order>("SELECT id, owner_id, total FROM orders WHERE id = $1")
        .bind(id)
        .fetch_one(&db)
        .await?;
    let _ = user;
    Ok(Json(order))
}

async fn list_items(State(db): State<Db>, Query(q): Query<ItemQuery>) -> Result<Json<Vec<Item>>, ApiError> {
    let rows = sqlx::query_as::<_, Item>("SELECT id, name FROM items WHERE category = $1 ORDER BY id")
        .bind(&q.category)
        .fetch_all(&db)
        .await?;
    Ok(Json(rows))
}

async fn search(Query(q): Query<Search>) -> Html<String> {
    Html(format!("<h1>Results for {}</h1>", q.term))
}

async fn download(Path(name): Path<String>) -> Result<Vec<u8>, ApiError> {
    Ok(tokio::fs::read(format!("/srv/exports/{}", name)).await?)
}

fn admin_router() -> Router<Db> {
    Router::new().route("/users", get(admin_list_users)).route("/refunds", get(admin_refunds))
}

pub fn router() -> Router<Db> {
    Router::new()
        .route("/orders/:id", get(get_order))
        .route("/items", get(list_items))
        .route("/search", get(search))
        .route("/exports/:name", get(download))
        .layer(from_fn(require_session))
        .nest("/admin", admin_router())
}
