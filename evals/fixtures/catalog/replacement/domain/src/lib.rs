//! Catalog rules shared by the Axum server and browser clients. Portable: no I/O, no server dependencies.
use serde::Serialize;

#[derive(Debug, PartialEq, Serialize)]
pub struct Item {
    pub id: u32,
    pub name: &'static str,
    pub category: &'static str,
}

pub const ITEMS: &[Item] = &[
    Item { id: 11, name: "Field notes", category: "paper" },
    Item { id: 20, name: "Málaga map", category: "paper" },
    Item { id: 31, name: "Oak stamp", category: "wood" },
];

pub const CATEGORIES: &[&str] = &["", "paper", "wood", "metal"];

/// The legacy contract rejects unknown categories and a repeated `category` parameter.
#[derive(Debug, PartialEq)]
pub struct InvalidCategory;

/// Parse the raw query string and return the selected category and matching items, in catalog order.
pub fn catalog(query: Option<&str>) -> Result<(String, Vec<&'static Item>), InvalidCategory> {
    let mut fields = form_urlencoded::parse(query.unwrap_or_default().as_bytes()).filter(|(key, _)| key == "category");
    let category = fields.next().map(|(_, value)| value.into_owned()).unwrap_or_default();
    if fields.next().is_some() || !CATEGORIES.contains(&category.as_str()) {
        return Err(InvalidCategory);
    }
    let items = ITEMS.iter().filter(|row| category.is_empty() || category == row.category).collect();
    Ok((category, items))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ids(query: &str) -> Vec<u32> {
        catalog(Some(query)).unwrap().1.iter().map(|row| row.id).collect()
    }

    #[test]
    fn filters_in_catalog_order() {
        assert_eq!(ids(""), [11, 20, 31]);
        assert_eq!(ids("category=wood"), [31]);
        assert!(ids("category=metal").is_empty());
    }

    #[test]
    fn rejects_unknown_and_repeated_categories() {
        assert_eq!(catalog(Some("category=unknown")), Err(InvalidCategory));
        assert_eq!(catalog(Some("category=wood&category=paper")), Err(InvalidCategory));
    }
}
