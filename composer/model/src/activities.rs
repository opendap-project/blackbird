//! The developer activities the composer can start in place of the product (SYS-071), as data
//! (`activities.toml`), and which one the activity flag asks for. Platform-agnostic: the Linux
//! composer reads the flag and starts the program.

use serde::Deserialize;

/// The schema id `activities.toml` carries.
pub const SCHEMA: &str = "blackbird.activities/v1";

/// The catalogue built into the composer.
const CATALOGUE: &str = include_str!("../activities.toml");

/// One developer activity.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Activity {
    /// The name the flag gives.
    pub name: String,
    /// The crate that installs its program.
    #[serde(rename = "crate")]
    pub krate: String,
    /// The program the composer starts.
    pub program: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct File {
    schema: String,
    #[serde(default)]
    activity: Vec<Activity>,
}

/// The activities of one `activities.toml` text: its schema, every key known, names unique.
pub fn parse(text: &str) -> Result<Vec<Activity>, String> {
    let file: File = toml::from_str(text).map_err(|e| e.to_string())?;
    if file.schema != SCHEMA {
        return Err(format!("schema {} is not {SCHEMA}", file.schema));
    }
    for (i, a) in file.activity.iter().enumerate() {
        if file.activity[..i].iter().any(|b| b.name == a.name) {
            return Err(format!("activity {} is listed twice", a.name));
        }
    }
    Ok(file.activity)
}

/// The activities built into the composer.
pub fn catalogue() -> Vec<Activity> {
    // Checked by the tests: the built-in file always parses.
    parse(CATALOGUE).unwrap_or_default()
}

/// What the activity flag asks for.
#[derive(Debug, PartialEq, Eq)]
pub enum Choice<'a> {
    /// No flag: the product.
    Product,
    /// A known activity, in place of the product.
    Start(&'a Activity),
    /// A name no activity has: the product, and the known names to report.
    Unknown { name: String, known: Vec<&'a str> },
}

/// The activity the flag names: the environment's value first, else the run file's; blank is no flag.
pub fn choose<'a>(list: &'a [Activity], env: Option<&str>, file: Option<&str>) -> Choice<'a> {
    let Some(name) = env.or(file).map(str::trim).filter(|n| !n.is_empty()) else {
        return Choice::Product;
    };
    match list.iter().find(|a| a.name == name) {
        Some(a) => Choice::Start(a),
        None => Choice::Unknown {
            name: name.to_string(),
            known: list.iter().map(|a| a.name.as_str()).collect(),
        },
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_built_in_catalogue_parses() {
        let list = parse(CATALOGUE).expect("activities.toml");
        assert!(list.iter().any(|a| a.name == "ui-primitives"));
        assert_eq!(catalogue(), list);
    }

    #[test]
    fn each_program_is_where_its_crate_installs_it() {
        let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let workspace: toml::Table =
            toml::from_str(&std::fs::read_to_string(root.join("Cargo.toml")).unwrap()).unwrap();
        let members = workspace["workspace"]["members"].as_array().unwrap();
        for a in catalogue() {
            let manifest = members
                .iter()
                .filter_map(|m| m.as_str())
                .map(|m| root.join(m).join("Cargo.toml"))
                .find(|p| {
                    let t: toml::Table =
                        toml::from_str(&std::fs::read_to_string(p).unwrap()).unwrap();
                    t["package"]["name"].as_str() == Some(a.krate.as_str())
                })
                .unwrap_or_else(|| panic!("{}: no workspace crate {}", a.name, a.krate));
            let t: toml::Table =
                toml::from_str(&std::fs::read_to_string(&manifest).unwrap()).unwrap();
            let bins: Vec<String> = t["bin"]
                .as_array()
                .unwrap()
                .iter()
                .map(|b| format!("/usr/lib/blackbird/{}", b["name"].as_str().unwrap()))
                .collect();
            assert!(
                bins.contains(&a.program),
                "{}: {} not in {bins:?}",
                a.name,
                a.program
            );
        }
    }

    fn list() -> Vec<Activity> {
        parse(
            "schema = \"blackbird.activities/v1\"\n\
             [[activity]]\nname = \"a\"\ncrate = \"c\"\nprogram = \"/usr/lib/blackbird/a\"\n",
        )
        .unwrap()
    }

    #[test]
    fn no_flag_or_a_blank_one_is_the_product() {
        let l = list();
        assert_eq!(choose(&l, None, None), Choice::Product);
        assert_eq!(choose(&l, None, Some(" \n")), Choice::Product);
    }

    #[test]
    fn the_environment_wins_over_the_run_file() {
        let l = list();
        assert_eq!(choose(&l, Some("a"), Some("b")), Choice::Start(&l[0]));
        assert_eq!(choose(&l, None, Some("a\n")), Choice::Start(&l[0]));
    }

    #[test]
    fn an_unknown_name_reports_the_known_ones() {
        let l = list();
        assert_eq!(
            choose(&l, None, Some("b")),
            Choice::Unknown {
                name: "b".into(),
                known: vec!["a"]
            }
        );
    }

    #[test]
    fn bad_files_are_refused() {
        assert!(parse("schema = \"x/v1\"").is_err());
        assert!(parse("schema = \"blackbird.activities/v1\"\nextra = 1").is_err());
        let twice = "schema = \"blackbird.activities/v1\"\n\
                     [[activity]]\nname = \"a\"\ncrate = \"c\"\nprogram = \"p\"\n\
                     [[activity]]\nname = \"a\"\ncrate = \"c\"\nprogram = \"q\"\n";
        assert!(parse(twice).unwrap_err().contains("twice"));
    }
}
