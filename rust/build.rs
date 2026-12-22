use std::env;

fn main() {
    let profile = env::var("PROFILE").expect("Cargo must set PROFILE");
    let opt_level = env::var("OPT_LEVEL").expect("Cargo must set OPT_LEVEL");
    println!("cargo:rustc-env=MOLSYSMT_RUST_PROFILE={profile}");
    println!("cargo:rustc-env=MOLSYSMT_RUST_OPT_LEVEL={opt_level}");
    println!("cargo:rerun-if-changed=build.rs");
}
