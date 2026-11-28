use axum::{Json, Router, extract::RawQuery, http::StatusCode, response::Html, routing::get};
use leptos::prelude::*;
use serde::Serialize;
use serde_json::{Value, json};
use std::{env, fs};
use tokio::net::TcpListener;

#[derive(Serialize)]
struct Item {
    id: u32,
    name: &'static str,
    category: &'static str,
}

const ITEMS: &[Item] = &[
    Item {
        id: 11,
        name: "Field notes",
        category: "paper",
    },
    Item {
        id: 20,
        name: "Málaga map",
        category: "paper",
    },
    Item {
        id: 31,
        name: "Oak stamp",
        category: "wood",
    },
];

fn catalog(query: Option<&str>) -> Result<(String, Vec<&'static Item>), StatusCode> {
    let mut fields = form_urlencoded::parse(query.unwrap_or_default().as_bytes())
        .filter(|(key, _)| key == "category");
    let category = fields
        .next()
        .map(|(_, value)| value.into_owned())
        .unwrap_or_default();
    if fields.next().is_some() || !["", "paper", "wood", "metal"].contains(&category.as_str()) {
        return Err(StatusCode::BAD_REQUEST);
    }
    let items = ITEMS
        .iter()
        .filter(|row| category.is_empty() || category == row.category)
        .collect();
    Ok((category, items))
}

async fn items(RawQuery(query): RawQuery) -> (StatusCode, Json<Value>) {
    match catalog(query.as_deref()) {
        Ok((_, rows)) => (StatusCode::OK, Json(json!({"items": rows}))),
        Err(status) => (status, Json(json!({"error":"invalid_category"}))),
    }
}

async fn page(RawQuery(query): RawQuery) -> (StatusCode, Html<String>) {
    let (status, category, result) = match catalog(query.as_deref()) {
        Ok((category, rows)) => {
            let list = if rows.is_empty() {
                view! { <p role="status">"No matching items"</p> }.into_any()
            } else {
                view! {<ul>{rows.into_iter().map(|row| view! { <li>{row.name}</li> }).collect_view()}</ul>}.into_any()
            };
            (StatusCode::OK, category, list)
        }
        Err(status) => (
            status,
            String::new(),
            view! { <p role="alert">"Choose a supported category"</p> }.into_any(),
        ),
    };
    let options = [
        ("", "All"),
        ("paper", "Paper"),
        ("wood", "Wood"),
        ("metal", "Metal"),
    ]
    .into_iter()
    .map(|(id, label)| view! {<option value=id selected={category == id}>{label}</option>})
    .collect_view();
    let html = view! {
        <html lang="en"><head><meta charset="utf-8"/><title>"Field catalog"</title></head>
        <body><main><h1>"Field catalog"</h1><form action="/" method="get">
        <label>"Category "<select name="category">{options}</select></label><button>"Filter"</button>
        </form>{result}</main></body></html>
    }.to_html();
    (status, Html(format!("<!doctype html>{html}")))
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let listener = TcpListener::bind(("127.0.0.1", 0)).await?;
    fs::write(
        env::var("PORT_FILE")?,
        listener.local_addr()?.port().to_string(),
    )?;
    axum::serve(
        listener,
        Router::new()
            .route("/api/items", get(items))
            .route("/", get(page)),
    )
    .await?;
    Ok(())
}
