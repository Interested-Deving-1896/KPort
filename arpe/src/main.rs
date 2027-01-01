use clap::{Parser, Subcommand};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::Read,
    path::{Component, Path, PathBuf},
    process::{Command, Stdio},
};
use tempfile::Builder;
use walkdir::WalkDir;

#[derive(Parser)]
#[command(name = "arpe", version, about = "Agnostic Release Pipeline Engine")]
struct Cli {
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Fetch a Git source, verify its checkout, and stage it into a mounted BDFS blend namespace.
    Import {
        #[arg(long)]
        source: String,
        #[arg(long, default_value = "HEAD")]
        revision: String,
        #[arg(long)]
        package: String,
        /// Path to an already-mounted BDFS blended namespace. ARPE never mounts filesystems itself.
        #[arg(long)]
        namespace_root: PathBuf,
        /// Relative path below the namespace root; defaults to packages/<package>/<resolved-commit>.
        #[arg(long)]
        namespace_path: Option<PathBuf>,
    },
    /// Verify file hashes and source metadata in an existing ARPE release manifest.
    Verify {
        #[arg(long)]
        release_dir: PathBuf,
    },
    /// Validate a KPort package admission record without executing package scripts.
    Admit {
        #[arg(long)]
        manifest: PathBuf,
    },
    /// Import only the exact Git source and target bound by a validated KPort admission record.
    ImportAdmitted {
        #[arg(long)]
        manifest: PathBuf,
        /// KPort repository root used to verify the exact Pacscript digest.
        #[arg(long)]
        repo_root: PathBuf,
        /// Target values must exactly match the admitted record.
        #[arg(long)]
        architecture: String,
        #[arg(long)]
        target_triple: String,
        #[arg(long)]
        abi: String,
        /// Existing, operator-selected BDFS blended namespace; ARPE never mounts it.
        #[arg(long)]
        namespace_root: PathBuf,
        #[arg(long)]
        namespace_path: Option<PathBuf>,
    },
    /// Export a verified KPort release as a BDFS v1 fixture-only job contract.
    /// This writes metadata only; it never dispatches a build or authorizes execution.
    ExportBdfsJob {
        #[arg(long)]
        admission: PathBuf,
        #[arg(long)]
        release_dir: PathBuf,
        #[arg(long)]
        job_id: String,
        #[arg(long)]
        recipe_id: String,
        #[arg(long)]
        recipe_version: String,
        #[arg(long)]
        recipe_sha256: String,
        #[arg(long)]
        toolchain_name: String,
        #[arg(long)]
        toolchain_version: String,
        #[arg(long)]
        toolchain_sha256: String,
        #[arg(long)]
        os: String,
        #[arg(long)]
        libc: String,
        #[arg(long)]
        timeout_seconds: u64,
        #[arg(long)]
        memory_mb: u64,
        #[arg(long)]
        disk_mb: u64,
        /// New output path; existing files are never overwritten.
        #[arg(long)]
        output: PathBuf,
    },
}

#[derive(Debug, Serialize, Deserialize)]
struct ReleaseManifest {
    schema_version: u32,
    engine: String,
    package: String,
    source_url: String,
    requested_revision: String,
    resolved_commit: String,
    resolved_tree: String,
    namespace_path: String,
    files: Vec<FileRecord>,
}

#[derive(Debug, Serialize, Deserialize)]
struct FileRecord {
    path: String,
    size: u64,
    sha256: String,
}

fn main() {
    if let Err(error) = run() {
        eprintln!("arpe: error: {error}");
        std::process::exit(1);
    }
}

fn run() -> Result<(), String> {
    match Cli::parse().command {
        Commands::Import {
            source,
            revision,
            package,
            namespace_root,
            namespace_path,
        } => import_source(
            &source,
            &revision,
            &package,
            &namespace_root,
            namespace_path.as_deref(),
        ),
        Commands::Verify { release_dir } => verify_release(&release_dir),
        Commands::Admit { manifest } => {
            validate_admission(&manifest)?;
            println!(
                "admission: valid KPort→ARPE v1 record (validation only; no execution authority)"
            );
            Ok(())
        }
        Commands::ImportAdmitted {
            manifest,
            repo_root,
            architecture,
            target_triple,
            abi,
            namespace_root,
            namespace_path,
        } => import_admitted(
            &manifest,
            &repo_root,
            &architecture,
            &target_triple,
            &abi,
            &namespace_root,
            namespace_path.as_deref(),
        ),
        Commands::ExportBdfsJob {
            admission,
            release_dir,
            job_id,
            recipe_id,
            recipe_version,
            recipe_sha256,
            toolchain_name,
            toolchain_version,
            toolchain_sha256,
            os,
            libc,
            timeout_seconds,
            memory_mb,
            disk_mb,
            output,
        } => {
            let options = BdfsJobOptions {
                job_id,
                recipe_id,
                recipe_version,
                recipe_sha256,
                toolchain_name,
                toolchain_version,
                toolchain_sha256,
                os,
                libc,
                timeout_seconds,
                memory_mb,
                disk_mb,
            };
            let job = create_bdfs_job(&admission, &release_dir, &options)?;
            let bytes = serde_json::to_vec_pretty(&job)
                .map_err(|e| format!("cannot serialize BDFS job contract: {e}"))?;
            write_new_file(&output, &bytes)?;
            let digest = format!("{:x}", Sha256::digest(&bytes));
            println!(
                "wrote fixture-only BDFS job {} to {} (sha256={}); execution_authorized=false",
                options.job_id,
                output.display(),
                digest
            );
            Ok(())
        }
    }
}

fn valid_identifier(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 128
        && value
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_' | '.' | '+'))
        && value != "."
        && value != ".."
}

fn validate_relative_path(path: &Path) -> Result<(), String> {
    if path.as_os_str().is_empty() {
        return Err("namespace path must not be empty".into());
    }
    for component in path.components() {
        match component {
            Component::Normal(_) => {}
            _ => return Err("namespace path must be a clean relative path without '.', '..', or root components".into()),
        }
    }
    Ok(())
}

fn prepare_namespace_destination(root: &Path, relative: &Path) -> Result<PathBuf, String> {
    validate_relative_path(relative)?;
    let file_name = relative
        .file_name()
        .ok_or_else(|| "namespace destination must name a release directory".to_string())?;
    let mut parent = root.to_path_buf();

    if let Some(parent_relative) = relative.parent() {
        for component in parent_relative.components() {
            let name = match component {
                Component::Normal(name) => name,
                _ => return Err("namespace parent contains an unsafe path component".into()),
            };
            parent.push(name);
            match fs::symlink_metadata(&parent) {
                Ok(metadata) => {
                    if metadata.file_type().is_symlink() || !metadata.is_dir() {
                        return Err(format!(
                            "namespace parent {} must be a real directory, not a symlink or non-directory",
                            parent.display()
                        ));
                    }
                }
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                    fs::create_dir(&parent).map_err(|e| {
                        format!(
                            "cannot create namespace directory {}: {e}",
                            parent.display()
                        )
                    })?;
                }
                Err(error) => {
                    return Err(format!(
                        "cannot inspect namespace directory {}: {error}",
                        parent.display()
                    ));
                }
            }
            let canonical = fs::canonicalize(&parent).map_err(|e| {
                format!(
                    "cannot resolve namespace directory {}: {e}",
                    parent.display()
                )
            })?;
            if !canonical.starts_with(root) {
                return Err("namespace destination escapes the mounted namespace root".into());
            }
            parent = canonical;
        }
    }

    let destination = parent.join(file_name);
    match fs::symlink_metadata(&destination) {
        Ok(_) => Err(format!(
            "destination already exists: {}; refusing to overwrite a published release",
            destination.display()
        )),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(destination),
        Err(error) => Err(format!(
            "cannot inspect namespace destination {}: {error}",
            destination.display()
        )),
    }
}

fn validate_source_url(source: &str) -> Result<String, String> {
    let parsed = url::Url::parse(source).map_err(|_| {
        "source must be an absolute HTTPS, SSH, or file URL (use ssh:// form for SSH)".to_string()
    })?;
    if !matches!(parsed.scheme(), "https" | "ssh" | "file") {
        return Err("only https, ssh, and file Git source URLs are supported".into());
    }
    if parsed.password().is_some() || (parsed.scheme() != "ssh" && !parsed.username().is_empty()) {
        return Err("credentials must not be embedded in source URLs; use Git credential helpers or SSH agents".into());
    }
    if parsed.query().is_some() || parsed.fragment().is_some() {
        return Err("source URLs must not contain query strings or fragments".into());
    }
    Ok(parsed.to_string())
}

fn git<I, S>(args: I, cwd: Option<&Path>) -> Result<String, String>
where
    I: IntoIterator<Item = S>,
    S: AsRef<std::ffi::OsStr>,
{
    let mut command = Command::new("git");
    command
        .args(args)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    if let Some(path) = cwd {
        command.current_dir(path);
    }
    let output = command
        .output()
        .map_err(|e| format!("could not execute git: {e}"))?;
    if !output.status.success() {
        return Err(format!(
            "git command failed: {}",
            String::from_utf8_lossy(&output.stderr).trim()
        ));
    }
    String::from_utf8(output.stdout).map_err(|e| format!("git returned non-UTF-8 output: {e}"))
}

fn collect_files(root: &Path, exclude_release_manifest: bool) -> Result<Vec<FileRecord>, String> {
    let mut files = Vec::new();
    for entry in WalkDir::new(root).follow_links(false).sort_by_file_name() {
        let entry = entry.map_err(|e| format!("cannot walk source tree: {e}"))?;
        if entry.path() == root {
            continue;
        }
        let relative = entry.path().strip_prefix(root).map_err(|e| e.to_string())?;
        if relative.components().any(|c| c.as_os_str() == ".git")
            || (exclude_release_manifest && relative == Path::new("arpe-release.json"))
        {
            continue;
        }
        let metadata = fs::symlink_metadata(entry.path())
            .map_err(|e| format!("cannot inspect {}: {e}", relative.display()))?;
        if metadata.file_type().is_symlink() {
            return Err(format!(
                "source contains symlink {}; refusing an ambiguous namespace export",
                relative.display()
            ));
        }
        if metadata.is_dir() {
            continue;
        }
        if !metadata.is_file() {
            return Err(format!(
                "source contains unsupported filesystem entry {}",
                relative.display()
            ));
        }
        let mut file = fs::File::open(entry.path())
            .map_err(|e| format!("cannot open {}: {e}", relative.display()))?;
        let mut hasher = Sha256::new();
        let mut buffer = [0u8; 64 * 1024];
        let prefix_len = file
            .read(&mut buffer)
            .map_err(|e| format!("cannot read {}: {e}", relative.display()))?;
        if buffer[..prefix_len].starts_with(b"version https://git-lfs.github.com/spec/v1") {
            return Err(format!(
                "source contains an unresolved Git LFS pointer at {}; LFS object materialization is not supported in ARPE v1",
                relative.display()
            ));
        }
        hasher.update(&buffer[..prefix_len]);
        loop {
            let count = file
                .read(&mut buffer)
                .map_err(|e| format!("cannot hash {}: {e}", relative.display()))?;
            if count == 0 {
                break;
            }
            hasher.update(&buffer[..count]);
        }
        let digest = format!("{:x}", hasher.finalize());
        files.push(FileRecord {
            path: relative.to_string_lossy().replace('\\', "/"),
            size: metadata.len(),
            sha256: digest,
        });
    }
    files.sort_by(|a, b| a.path.cmp(&b.path));
    Ok(files)
}

fn copy_tree(source: &Path, destination: &Path) -> Result<(), String> {
    for entry in WalkDir::new(source).follow_links(false).sort_by_file_name() {
        let entry = entry.map_err(|e| format!("cannot walk checked-out source: {e}"))?;
        if entry.path() == source {
            continue;
        }
        let relative = entry
            .path()
            .strip_prefix(source)
            .map_err(|e| e.to_string())?;
        if relative.components().any(|c| c.as_os_str() == ".git") {
            continue;
        }
        let metadata = fs::symlink_metadata(entry.path()).map_err(|e| e.to_string())?;
        if metadata.file_type().is_symlink() {
            return Err(format!(
                "source contains symlink {}; export rejected",
                relative.display()
            ));
        }
        let target = destination.join(relative);
        if metadata.is_dir() {
            fs::create_dir_all(&target)
                .map_err(|e| format!("cannot create {}: {e}", target.display()))?;
        } else if metadata.is_file() {
            if let Some(parent) = target.parent() {
                fs::create_dir_all(parent).map_err(|e| e.to_string())?;
            }
            fs::copy(entry.path(), &target)
                .map_err(|e| format!("cannot copy {}: {e}", relative.display()))?;
        } else {
            return Err(format!("unsupported source entry {}", relative.display()));
        }
    }
    Ok(())
}

fn import_source(
    source: &str,
    revision: &str,
    package: &str,
    namespace_root: &Path,
    namespace_path: Option<&Path>,
) -> Result<(), String> {
    if !valid_identifier(package) {
        return Err(
            "package identifier may contain only ASCII letters, digits, '.', '+', '_' or '-'"
                .into(),
        );
    }
    if revision.is_empty() || revision.starts_with('-') || revision.chars().any(char::is_control) {
        return Err(
            "revision must be a non-empty Git ref or commit and must not begin with '-'".into(),
        );
    }
    let source_url = validate_source_url(source)?;
    let requested_namespace_path = namespace_path.map(Path::to_path_buf);
    if let Some(path) = requested_namespace_path.as_deref() {
        validate_relative_path(path)?;
    }

    if !namespace_root.is_dir() {
        return Err("namespace root must already exist and be a mounted, writable BDFS blended namespace; ARPE will not create or mount it".into());
    }
    let root = fs::canonicalize(namespace_root)
        .map_err(|e| format!("cannot resolve namespace root: {e}"))?;

    let checkout = Builder::new()
        .prefix("arpe-source-")
        .tempdir()
        .map_err(|e| e.to_string())?;
    let checkout_path = checkout.path().join("repo");
    git(
        [
            "clone",
            "--quiet",
            "--no-tags",
            "--filter=blob:none",
            "--no-checkout",
            "--",
            &source_url,
            checkout_path.to_str().ok_or("invalid checkout path")?,
        ],
        None,
    )?;
    // Fetch the requested ref explicitly: --no-tags keeps the clone lean, but
    // must not prevent callers from selecting a tag or non-default branch.
    git(
        ["fetch", "--quiet", "--no-tags", "origin", revision],
        Some(&checkout_path),
    )?;
    git(
        ["checkout", "--quiet", "--detach", "FETCH_HEAD"],
        Some(&checkout_path),
    )?;
    let tree = git(
        ["ls-tree", "-r", "--full-tree", "HEAD"],
        Some(&checkout_path),
    )?;
    if tree.lines().any(|line| line.starts_with("160000 commit ")) {
        return Err("source contains Git submodules; recursive submodule acquisition and per-submodule provenance are not supported in ARPE v1".into());
    }
    let resolved_commit = git(["rev-parse", "HEAD"], Some(&checkout_path))?
        .trim()
        .to_string();
    if !matches!(resolved_commit.len(), 40 | 64)
        || !resolved_commit.chars().all(|c| c.is_ascii_hexdigit())
    {
        return Err("Git did not return a full commit object ID".into());
    }
    if matches!(revision.len(), 40 | 64)
        && revision.chars().all(|c| c.is_ascii_hexdigit())
        && !resolved_commit.eq_ignore_ascii_case(revision)
    {
        return Err("fetched Git commit does not match the immutable admitted revision".into());
    }
    let resolved_tree = git(["rev-parse", "HEAD^{tree}"], Some(&checkout_path))?
        .trim()
        .to_string();
    if !matches!(resolved_tree.len(), 40 | 64)
        || !resolved_tree.chars().all(|c| c.is_ascii_hexdigit())
    {
        return Err("Git did not return a full tree object ID".into());
    }

    // Immutable, version-addressed releases may coexist without replacing one another.
    let relative = requested_namespace_path.unwrap_or_else(|| {
        PathBuf::from("packages")
            .join(package)
            .join(&resolved_commit)
    });
    validate_relative_path(&relative)?;
    // Create each parent component only after rejecting symlinks. In particular,
    // never use create_dir_all through an untrusted symlink before containment checks.
    let final_dir = prepare_namespace_destination(&root, &relative)?;

    let files = collect_files(&checkout_path, false)?;
    if files.is_empty() {
        return Err("source checkout is empty; refusing to publish an empty release".into());
    }
    if files.iter().any(|file| file.path == "arpe-release.json") {
        return Err("source contains reserved path arpe-release.json; refusing to replace source content with the release manifest".into());
    }
    let staging = Builder::new()
        .prefix(".arpe-staging-")
        .tempdir_in(&root)
        .map_err(|e| e.to_string())?;
    copy_tree(&checkout_path, staging.path())?;
    let manifest = ReleaseManifest {
        schema_version: 1,
        engine: "KPort ARPE".into(),
        package: package.into(),
        source_url,
        requested_revision: revision.into(),
        resolved_commit,
        resolved_tree,
        namespace_path: relative.to_string_lossy().replace('\\', "/"),
        files,
    };
    let manifest_path = staging.path().join("arpe-release.json");
    let serialized = serde_json::to_vec_pretty(&manifest).map_err(|e| e.to_string())?;
    fs::write(&manifest_path, serialized)
        .map_err(|e| format!("cannot write release manifest: {e}"))?;
    let staging_path = staging.path().to_path_buf();
    fs::rename(&staging_path, &final_dir)
        .map_err(|e| format!("cannot atomically promote release into BDFS namespace: {e}"))?;
    println!(
        "{}",
        serde_json::to_string_pretty(&manifest).map_err(|e| e.to_string())?
    );
    Ok(())
}

fn validate_admission(path: &Path) -> Result<(), String> {
    let raw = fs::read(path).map_err(|e| format!("cannot read admission record: {e}"))?;
    let record: serde_json::Value =
        serde_json::from_slice(&raw).map_err(|e| format!("invalid admission JSON: {e}"))?;
    let object = record
        .as_object()
        .ok_or("admission record must be a JSON object")?;
    let mut errors = Vec::new();

    if object.get("contract_version").and_then(|v| v.as_str()) != Some("1.0.0") {
        errors.push("contract_version must be 1.0.0");
    }

    match object.get("package").and_then(|v| v.as_object()) {
        Some(package) => {
            let name = package.get("name").and_then(|v| v.as_str()).unwrap_or("");
            if name.is_empty()
                || name.len() > 128
                || !name.bytes().all(|c| {
                    c.is_ascii_lowercase()
                        || c.is_ascii_digit()
                        || matches!(c, b'+' | b'.' | b'_' | b'-')
                })
            {
                errors.push("package.name is invalid");
            }
            for field in ["version", "category"] {
                if package
                    .get(field)
                    .and_then(|v| v.as_str())
                    .filter(|v| !v.is_empty())
                    .is_none()
                {
                    errors.push("package.version and package.category are required");
                }
            }
            if let Some(category) = package.get("category").and_then(|v| v.as_str()) {
                let category_path = Path::new(category);
                if category_path.is_absolute()
                    || category_path
                        .components()
                        .any(|c| !matches!(c, Component::Normal(_)))
                {
                    errors.push("package.category must be a clean relative category path");
                }
            }
            let pacscript = package
                .get("pacscript_path")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            if !pacscript.starts_with("packages/")
                || !pacscript.ends_with(".pacscript")
                || Path::new(pacscript)
                    .components()
                    .any(|c| !matches!(c, Component::Normal(_)))
            {
                errors.push("package.pacscript_path must be a safe packages/*.pacscript path");
            }
            let digest = package
                .get("pacscript_sha256")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            if digest.len() != 64
                || !digest
                    .bytes()
                    .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
            {
                errors.push("package.pacscript_sha256 must be lowercase SHA-256 hex");
            }
        }
        None => errors.push("package must be an object"),
    }

    match object.get("source").and_then(|v| v.as_object()) {
        Some(source) => {
            if source.get("kind").and_then(|v| v.as_str()) != Some("git") {
                errors.push("only explicit Git sources are supported");
            }
            let source_url = source.get("git_url").and_then(|v| v.as_str()).unwrap_or("");
            match url::Url::parse(source_url) {
                Ok(url)
                    if matches!(url.scheme(), "https" | "ssh")
                        && url.host_str().is_some()
                        && (url.scheme() == "ssh" || url.username().is_empty())
                        && url.password().is_none()
                        && url.query().is_none()
                        && url.fragment().is_none() => {}
                _ => errors.push("source.git_url must be credential-free HTTPS or SSH"),
            }
            let revision = source
                .get("revision")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            if !matches!(revision.len(), 40 | 64)
                || !revision.bytes().all(|c| c.is_ascii_hexdigit())
            {
                errors.push("source.revision must be a full immutable Git object ID");
            }
            if let Some(value) = source.get("subdirectory") {
                if !value.is_null() {
                    let subdirectory = value.as_str().unwrap_or("");
                    if subdirectory.is_empty()
                        || Path::new(subdirectory).is_absolute()
                        || Path::new(subdirectory)
                            .components()
                            .any(|c| !matches!(c, Component::Normal(_)))
                    {
                        errors.push("source.subdirectory must be null or a safe relative path");
                    }
                }
            }
        }
        None => errors.push("source must be an object"),
    }

    match object.get("target").and_then(|v| v.as_object()) {
        Some(target) => {
            let architecture = target
                .get("architecture")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            if !["i686", "x86_64", "aarch64", "riscv64"].contains(&architecture) {
                errors.push("target.architecture is unsupported");
            }
            for field in ["target_triple", "abi"] {
                if target
                    .get(field)
                    .and_then(|v| v.as_str())
                    .filter(|v| !v.is_empty())
                    .is_none()
                {
                    errors.push("target.target_triple and target.abi are required");
                }
            }
            if let Some(triple) = target.get("target_triple").and_then(|v| v.as_str()) {
                if !triple.starts_with(&format!("{architecture}-")) {
                    errors.push("target.target_triple prefix does not match target.architecture");
                }
            }
            if ![
                "declared",
                "cross_compile_only",
                "emulated",
                "native_tested",
                "hardware_validated",
            ]
            .contains(
                &target
                    .get("qualification")
                    .and_then(|v| v.as_str())
                    .unwrap_or(""),
            ) {
                errors.push("target.qualification is unsupported");
            }
            for field in ["cpu_min", "gpu_min"] {
                if !target.contains_key(field)
                    || !(target[field].is_null() || target[field].is_string())
                {
                    errors
                        .push("target.cpu_min and target.gpu_min must be explicit strings or null");
                }
            }
            if let Some(cpu_min) = target.get("cpu_min").and_then(|v| v.as_str()) {
                let supported = match architecture {
                    "i686" => ["i686-baseline", "i686-sse3"].contains(&cpu_min),
                    "x86_64" => {
                        ["x86-64-v1", "x86-64-v2", "x86-64-v3", "x86-64-v4"].contains(&cpu_min)
                    }
                    "aarch64" => ["aarch64-v8", "aarch64-v8.2", "aarch64-v9", "aarch64-v9.2"]
                        .contains(&cpu_min),
                    "riscv64" => ["riscv64-rv64gc", "riscv64-rv64gcv"].contains(&cpu_min),
                    _ => false,
                };
                if !supported {
                    errors.push("target.cpu_min is not valid for target.architecture");
                }
            }
            if let Some(gpu_min) = target.get("gpu_min").and_then(|v| v.as_str()) {
                if ![
                    "gpu-sw",
                    "gpu-gl2",
                    "gpu-gl4",
                    "gpu-vk12",
                    "gpu-vk13",
                    "gpu-mali-g52",
                    "gpu-mali-g610",
                    "gpu-immortalis-g715",
                    "gpu-adreno-6xx",
                    "gpu-adreno-7xx",
                    "gpu-img-bxm",
                ]
                .contains(&gpu_min)
                {
                    errors.push("target.gpu_min is unsupported");
                }
                if architecture == "i686" && !["gpu-sw", "gpu-gl2", "gpu-gl4"].contains(&gpu_min) {
                    errors.push("target.gpu_min exceeds the supported i686 GPU tier");
                }
            }
        }
        None => errors.push("target must be an object"),
    }

    let backend = object.get("backend").and_then(|v| v.as_object());
    if !backend.is_some_and(|value| {
        value.get("name").and_then(|v| v.as_str()) == Some("pacstall")
            && value
                .get("version")
                .and_then(|v| v.as_str())
                .is_some_and(|v| !v.is_empty())
            && value.get("package_format").and_then(|v| v.as_str()) == Some("deb")
    }) {
        errors.push("only a versioned Pacstall→deb backend is admitted");
    }

    match object.get("admission").and_then(|v| v.as_object()) {
        Some(admission) => {
            if admission.get("decision").and_then(|v| v.as_str()) != Some("admitted") {
                errors.push("admission.decision must be admitted");
            }
            if admission
                .get("policy_revision")
                .and_then(|v| v.as_str())
                .filter(|v| !v.is_empty())
                .is_none()
            {
                errors.push("admission.policy_revision is required");
            }
            if !admission
                .get("evidence")
                .and_then(|v| v.as_array())
                .is_some_and(|items| {
                    !items.is_empty()
                        && items
                            .iter()
                            .all(|v| v.as_str().is_some_and(|s| !s.is_empty()))
                })
            {
                errors.push("admission.evidence must contain evidence references");
            }
        }
        None => errors.push("admission must be an object"),
    }

    if !errors.is_empty() {
        return Err(format!("admission rejected:\n{}", errors.join("\n")));
    }
    Ok(())
}

fn import_admitted(
    manifest_path: &Path,
    repo_root: &Path,
    architecture: &str,
    target_triple: &str,
    abi: &str,
    namespace_root: &Path,
    namespace_path: Option<&Path>,
) -> Result<(), String> {
    validate_admission(manifest_path)?;
    let raw = fs::read(manifest_path).map_err(|e| format!("cannot read admission record: {e}"))?;
    let record: serde_json::Value =
        serde_json::from_slice(&raw).map_err(|e| format!("invalid admission JSON: {e}"))?;

    let package = record["package"]["name"]
        .as_str()
        .ok_or("admission package.name is missing")?;
    let pacscript_path = record["package"]["pacscript_path"]
        .as_str()
        .ok_or("admission package.pacscript_path is missing")?;
    let expected_digest = record["package"]["pacscript_sha256"]
        .as_str()
        .ok_or("admission package.pacscript_sha256 is missing")?;
    let category = record["package"]["category"]
        .as_str()
        .ok_or("admission package.category is missing")?;
    let relative_pacscript = Path::new(pacscript_path);
    validate_relative_path(relative_pacscript)?;
    if !pacscript_path.starts_with("packages/") {
        return Err("admission Pacscript path must be below packages/".into());
    }
    let expected_parent = Path::new("packages").join(category).join(package);
    if relative_pacscript.parent() != Some(expected_parent.as_path()) {
        return Err("admission Pacscript path does not match its package/category identity".into());
    }
    let filename = relative_pacscript
        .file_name()
        .and_then(|v| v.to_str())
        .unwrap_or("");
    let expected_filename = format!("{package}.pacscript");
    let slot_prefix = format!("{package}-");
    let is_base_filename = filename == expected_filename.as_str();
    let is_slot_filename = filename.starts_with(&slot_prefix) && filename.ends_with(".pacscript");
    if !is_base_filename && !is_slot_filename {
        return Err(
            "admission Pacscript filename does not match its package identity or slot".into(),
        );
    }
    let root = fs::canonicalize(repo_root)
        .map_err(|e| format!("cannot resolve KPort repository root: {e}"))?;
    let candidate = root.join(relative_pacscript);
    let metadata = fs::symlink_metadata(&candidate)
        .map_err(|e| format!("cannot inspect admitted Pacscript: {e}"))?;
    if metadata.file_type().is_symlink() || !metadata.is_file() {
        return Err("admitted Pacscript must be a regular, non-symlink file".into());
    }
    let actual_path = fs::canonicalize(&candidate)
        .map_err(|e| format!("cannot resolve admitted Pacscript: {e}"))?;
    if !actual_path.starts_with(&root) {
        return Err("admitted Pacscript escapes the KPort repository root".into());
    }
    let pacscript_bytes =
        fs::read(&actual_path).map_err(|e| format!("cannot read admitted Pacscript: {e}"))?;
    let mut hasher = Sha256::new();
    hasher.update(&pacscript_bytes);
    let actual_digest = format!("{:x}", hasher.finalize());
    if actual_digest != expected_digest {
        return Err("admitted Pacscript SHA-256 does not match the record".into());
    }

    let target = &record["target"];
    for (field, supplied) in [
        ("architecture", architecture),
        ("target_triple", target_triple),
        ("abi", abi),
    ] {
        if target[field].as_str() != Some(supplied) {
            return Err(format!(
                "requested target {field} does not match the admitted record"
            ));
        }
    }

    let source = &record["source"];
    if source.get("subdirectory").is_some_and(|v| !v.is_null()) {
        return Err("source.subdirectory is not supported by the ARPE v1 import adapter".into());
    }
    let git_url = source["git_url"]
        .as_str()
        .ok_or("admission source.git_url is missing")?;
    let revision = source["revision"]
        .as_str()
        .ok_or("admission source.revision is missing")?;
    import_source(git_url, revision, package, namespace_root, namespace_path)
}

#[derive(Debug)]
struct BdfsJobOptions {
    job_id: String,
    recipe_id: String,
    recipe_version: String,
    recipe_sha256: String,
    toolchain_name: String,
    toolchain_version: String,
    toolchain_sha256: String,
    os: String,
    libc: String,
    timeout_seconds: u64,
    memory_mb: u64,
    disk_mb: u64,
}

fn is_lower_hex(value: &str, lengths: &[usize]) -> bool {
    lengths.contains(&value.len())
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn valid_bdfs_job_id(value: &str) -> bool {
    (3..=64).contains(&value.len())
        && value.bytes().enumerate().all(|(index, byte)| {
            byte.is_ascii_lowercase()
                || byte.is_ascii_digit()
                || (index > 0 && matches!(byte, b'.' | b'-'))
        })
        && value.as_bytes()[0].is_ascii_alphanumeric()
}

fn valid_bdfs_recipe_id(value: &str) -> bool {
    (2..=64).contains(&value.len())
        && value.bytes().enumerate().all(|(index, byte)| {
            byte.is_ascii_lowercase()
                || byte.is_ascii_digit()
                || (index > 0 && matches!(byte, b'.' | b'_' | b'-'))
        })
        && value.as_bytes()[0].is_ascii_alphanumeric()
}

fn valid_bdfs_text(value: &str) -> bool {
    !value.trim().is_empty() && value.len() <= 128 && !value.chars().any(char::is_control)
}

fn validate_bdfs_job_options(options: &BdfsJobOptions) -> Result<(), String> {
    if !valid_bdfs_job_id(&options.job_id) {
        return Err("BDFS job_id must match [a-z0-9][a-z0-9.-]{2,63}".into());
    }
    if !valid_bdfs_recipe_id(&options.recipe_id) {
        return Err("BDFS recipe_id must match [a-z0-9][a-z0-9._-]{1,63}".into());
    }
    for (name, value) in [
        ("recipe_version", options.recipe_version.as_str()),
        ("toolchain_name", options.toolchain_name.as_str()),
        ("toolchain_version", options.toolchain_version.as_str()),
        ("os", options.os.as_str()),
        ("libc", options.libc.as_str()),
    ] {
        if !valid_bdfs_text(value) {
            return Err(format!(
                "{name} must be non-empty text without control characters"
            ));
        }
    }
    for (name, value) in [
        ("recipe_sha256", options.recipe_sha256.as_str()),
        ("toolchain_sha256", options.toolchain_sha256.as_str()),
    ] {
        if !is_lower_hex(value, &[64]) {
            return Err(format!("{name} must be lowercase SHA-256 hex"));
        }
    }
    for (name, value, maximum) in [
        ("timeout_seconds", options.timeout_seconds, 86_400),
        ("memory_mb", options.memory_mb, 1_048_576),
        ("disk_mb", options.disk_mb, 1_048_576),
    ] {
        if value == 0 || value > maximum {
            return Err(format!("{name} must be in the range 1..={maximum}"));
        }
    }
    Ok(())
}

fn create_bdfs_job(
    admission_path: &Path,
    release_dir: &Path,
    options: &BdfsJobOptions,
) -> Result<serde_json::Value, String> {
    validate_bdfs_job_options(options)?;
    let admission_metadata = fs::symlink_metadata(admission_path)
        .map_err(|e| format!("cannot inspect admission record: {e}"))?;
    if admission_metadata.file_type().is_symlink() || !admission_metadata.is_file() {
        return Err("admission record must be a regular, non-symlink file".into());
    }
    validate_admission(admission_path)?;

    let admission_raw =
        fs::read(admission_path).map_err(|e| format!("cannot read admission record: {e}"))?;
    let admission: serde_json::Value = serde_json::from_slice(&admission_raw)
        .map_err(|e| format!("invalid admission JSON: {e}"))?;
    let package = admission["package"]["name"]
        .as_str()
        .ok_or("admission package.name is missing")?;
    let admitted_source = admission["source"]["git_url"]
        .as_str()
        .ok_or("admission source.git_url is missing")?;
    let admitted_revision = admission["source"]["revision"]
        .as_str()
        .ok_or("admission source.revision is missing")?;
    let target = &admission["target"];
    let architecture = target["architecture"]
        .as_str()
        .ok_or("admission target.architecture is missing")?;
    let triple = target["target_triple"]
        .as_str()
        .ok_or("admission target.target_triple is missing")?;
    let abi = target["abi"]
        .as_str()
        .ok_or("admission target.abi is missing")?;
    for field in ["cpu_min", "gpu_min"] {
        if !target[field].is_null() {
            return Err(format!(
                "BDFS job v1 cannot preserve KPort target.{field}; refusing to drop a hardware requirement"
            ));
        }
    }
    if target["qualification"].as_str() != Some("declared") {
        return Err("BDFS job v1 cannot preserve non-declared KPort target qualification".into());
    }

    if release_dir.is_symlink() {
        return Err("release directory must not be a symlink".into());
    }
    let root = fs::canonicalize(release_dir)
        .map_err(|e| format!("cannot resolve release directory: {e}"))?;
    if !root.is_dir() {
        return Err("release directory must be a directory".into());
    }
    let manifest_path = root.join("arpe-release.json");
    let metadata = fs::symlink_metadata(&manifest_path)
        .map_err(|e| format!("cannot inspect release manifest: {e}"))?;
    if metadata.file_type().is_symlink() || !metadata.is_file() {
        return Err("release manifest must be a regular, non-symlink file".into());
    }
    let manifest_bytes =
        fs::read(&manifest_path).map_err(|e| format!("cannot read release manifest: {e}"))?;
    let manifest: ReleaseManifest = serde_json::from_slice(&manifest_bytes)
        .map_err(|e| format!("invalid release manifest: {e}"))?;
    verify_release(&root)?;

    if manifest.schema_version != 1 || manifest.engine != "KPort ARPE" {
        return Err("unsupported KPort ARPE release manifest".into());
    }
    if manifest.package != package {
        return Err("release package does not match the admitted KPort package".into());
    }
    if validate_source_url(admitted_source)? != manifest.source_url {
        return Err("release Git source does not match the admitted source URL".into());
    }
    let parsed_source = url::Url::parse(&manifest.source_url)
        .map_err(|_| "release Git source URL is invalid")?;
    if !parsed_source.username().is_empty() || parsed_source.password().is_some() {
        return Err(
            "BDFS job v1 rejects URL usernames; use a credential-free HTTPS or SSH URL".into(),
        );
    }
    if !is_lower_hex(&manifest.resolved_commit, &[40, 64])
        || !is_lower_hex(&manifest.resolved_tree, &[40, 64])
    {
        return Err(
            "release commit and tree identities must be lowercase full Git object IDs".into(),
        );
    }
    if !manifest
        .resolved_commit
        .eq_ignore_ascii_case(admitted_revision)
        || !manifest
            .requested_revision
            .eq_ignore_ascii_case(admitted_revision)
    {
        return Err(
            "release commit/revision does not match the immutable admitted Git revision".into(),
        );
    }
    validate_relative_path(Path::new(&manifest.namespace_path))?;
    if !root.ends_with(Path::new(&manifest.namespace_path)) {
        return Err(
            "release directory does not match the namespace_path recorded in arpe-release.json"
                .into(),
        );
    }

    let source_manifest_sha256 = format!("{:x}", Sha256::digest(&manifest_bytes));
    Ok(serde_json::json!({
        "schema_version": 1,
        "job_id": options.job_id,
        "mode": "fake-builder-contract",
        "execution_authorized": false,
        "source": {
            "repository": manifest.source_url,
            "commit": manifest.resolved_commit,
            "tree_sha": manifest.resolved_tree,
            "source_manifest_sha256": source_manifest_sha256
        },
        "recipe": {
            "id": options.recipe_id,
            "version": options.recipe_version,
            "sha256": options.recipe_sha256
        },
        "target": {
            "triple": triple,
            "os": options.os,
            "architecture": architecture,
            "abi": abi,
            "libc": options.libc
        },
        "toolchain": {
            "name": options.toolchain_name,
            "version": options.toolchain_version,
            "sha256": options.toolchain_sha256
        },
        "isolation": {
            "sandbox": "fixture-only",
            "network": false,
            "secrets": "none",
            "host_writes": false
        },
        "resource_limits": {
            "timeout_seconds": options.timeout_seconds,
            "memory_mb": options.memory_mb,
            "disk_mb": options.disk_mb
        }
    }))
}

fn write_new_file(path: &Path, bytes: &[u8]) -> Result<(), String> {
    use std::io::Write;
    let parent = path
        .parent()
        .filter(|parent| !parent.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    if !parent.is_dir() {
        return Err("BDFS job output parent must already exist".into());
    }
    let parent = fs::canonicalize(parent)
        .map_err(|e| format!("cannot resolve BDFS job output parent: {e}"))?;
    let name = path.file_name().ok_or("BDFS job output must name a file")?;
    let destination = parent.join(name);
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&destination)
        .map_err(|e| format!("cannot create BDFS job output without overwriting: {e}"))?;
    if let Err(error) = file.write_all(bytes).and_then(|_| file.sync_all()) {
        drop(file);
        let _ = fs::remove_file(&destination);
        return Err(format!("cannot persist BDFS job output: {error}"));
    }
    Ok(())
}

fn verify_release(release_dir: &Path) -> Result<(), String> {
    let manifest_path = release_dir.join("arpe-release.json");
    let raw = fs::read(&manifest_path).map_err(|e| format!("cannot read release manifest: {e}"))?;
    let manifest: ReleaseManifest =
        serde_json::from_slice(&raw).map_err(|e| format!("invalid release manifest: {e}"))?;
    if manifest.schema_version != 1 || manifest.engine != "KPort ARPE" {
        return Err("unsupported ARPE manifest schema or engine identifier".into());
    }
    if !matches!(manifest.resolved_commit.len(), 40 | 64)
        || !manifest
            .resolved_commit
            .chars()
            .all(|c| c.is_ascii_hexdigit())
        || !matches!(manifest.resolved_tree.len(), 40 | 64)
        || !manifest
            .resolved_tree
            .chars()
            .all(|c| c.is_ascii_hexdigit())
    {
        return Err("release manifest contains an invalid Git commit or tree object ID".into());
    }
    let actual = collect_files(release_dir, true)?;
    let mut expected = manifest.files;
    expected.sort_by(|a, b| a.path.cmp(&b.path));
    if actual.len() != expected.len() {
        return Err(format!(
            "file count mismatch: manifest has {}, release has {}",
            expected.len(),
            actual.len()
        ));
    }
    for (got, want) in actual.iter().zip(expected.iter()) {
        if got.path != want.path || got.size != want.size || got.sha256 != want.sha256 {
            return Err(format!("integrity mismatch for {}", want.path));
        }
    }
    println!(
        "verified {} files for {} at {}",
        actual.len(),
        manifest.package,
        manifest.resolved_commit
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identifiers_are_constrained() {
        assert!(valid_identifier("kf6-karchive"));
        assert!(valid_identifier("app+extras_1.0"));
        assert!(!valid_identifier("../escape"));
        assert!(!valid_identifier(""));
    }

    #[test]
    fn namespace_paths_must_be_relative_and_clean() {
        assert!(validate_relative_path(Path::new("packages/foo")).is_ok());
        assert!(validate_relative_path(Path::new("../outside")).is_err());
        assert!(validate_relative_path(Path::new("/absolute")).is_err());
        assert!(validate_relative_path(Path::new("")).is_err());
    }

    fn write_admission_fixture(repo_root: &Path, pacscript_digest: &str) -> PathBuf {
        let pacscript = repo_root.join("packages/gear/demo/demo.pacscript");
        fs::create_dir_all(pacscript.parent().unwrap()).unwrap();
        fs::write(&pacscript, b"fixture pacscript").unwrap();
        let manifest = repo_root.join("admission.json");
        let record = serde_json::json!({
            "contract_version": "1.0.0",
            "package": {
                "name": "demo",
                "version": "1.0.0",
                "category": "gear",
                "pacscript_path": "packages/gear/demo/demo.pacscript",
                "pacscript_sha256": pacscript_digest
            },
            "source": {
                "kind": "git",
                "git_url": "https://example.invalid/demo.git",
                "revision": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                "subdirectory": null
            },
            "target": {
                "architecture": "x86_64",
                "target_triple": "x86_64-linux-gnu",
                "abi": "gnu",
                "cpu_min": null,
                "gpu_min": null,
                "qualification": "declared"
            },
            "backend": {"name": "pacstall", "version": "1.0", "package_format": "deb"},
            "admission": {
                "decision": "admitted",
                "policy_revision": "fixture-policy-1",
                "evidence": ["fixture-evidence"]
            }
        });
        fs::write(&manifest, serde_json::to_vec(&record).unwrap()).unwrap();
        manifest
    }

    #[test]
    fn admitted_import_rejects_pacscript_digest_mismatch_before_source_fetch() {
        let repo = tempfile::tempdir().unwrap();
        let namespace = tempfile::tempdir().unwrap();
        let manifest = write_admission_fixture(repo.path(), &"0".repeat(64));
        let result = import_admitted(
            &manifest,
            repo.path(),
            "x86_64",
            "x86_64-linux-gnu",
            "gnu",
            namespace.path(),
            None,
        );
        assert!(result.unwrap_err().contains("Pacscript SHA-256"));
    }

    #[test]
    fn admitted_import_rejects_target_mismatch_before_source_fetch() {
        let repo = tempfile::tempdir().unwrap();
        let namespace = tempfile::tempdir().unwrap();
        let digest = format!("{:x}", Sha256::digest(b"fixture pacscript"));
        let manifest = write_admission_fixture(repo.path(), &digest);
        let result = import_admitted(
            &manifest,
            repo.path(),
            "aarch64",
            "aarch64-linux-gnu",
            "gnu",
            namespace.path(),
            None,
        );
        assert!(result.unwrap_err().contains("target architecture"));
    }

    #[cfg(unix)]
    #[test]
    fn namespace_parent_symlinks_are_rejected_before_outside_writes() {
        use std::os::unix::fs::symlink;

        let root = tempfile::tempdir().unwrap();
        let outside = tempfile::tempdir().unwrap();
        symlink(outside.path(), root.path().join("escape")).unwrap();

        let result =
            prepare_namespace_destination(root.path(), Path::new("escape/created/release"));
        assert!(result.is_err());
        assert!(!outside.path().join("created").exists());
    }

    #[test]
    fn source_urls_reject_embedded_credentials() {
        assert!(validate_source_url("https://github.com/example/project.git").is_ok());
        assert!(validate_source_url("https://user:token@example.com/project.git").is_err());
        assert!(validate_source_url("ssh://git@github.com/example/project.git").is_ok());
        assert!(validate_source_url("ftp://example.com/project.git").is_err());
    }

    fn bdfs_job_fixture(root: &Path) -> (PathBuf, PathBuf, BdfsJobOptions) {
        let admission_path = root.join("admission.json");
        let commit = "b".repeat(40);
        let release_dir = root.join("packages").join("demo").join(&commit);
        fs::create_dir_all(&release_dir).unwrap();
        let payload = b"fixture source";
        fs::write(release_dir.join("payload.txt"), payload).unwrap();
        let files = collect_files(&release_dir, false).unwrap();
        let tree = "c".repeat(40);
        let manifest = ReleaseManifest {
            schema_version: 1,
            engine: "KPort ARPE".into(),
            package: "demo".into(),
            source_url: "https://example.invalid/demo.git".into(),
            requested_revision: commit.clone(),
            resolved_commit: commit.clone(),
            resolved_tree: tree,
            namespace_path: format!("packages/demo/{commit}"),
            files,
        };
        fs::write(
            release_dir.join("arpe-release.json"),
            serde_json::to_vec_pretty(&manifest).unwrap(),
        )
        .unwrap();
        let pacscript_digest = format!("{:x}", Sha256::digest(b"fixture pacscript"));
        let admission = serde_json::json!({
            "contract_version": "1.0.0",
            "package": {
                "name": "demo",
                "version": "1.0.0",
                "category": "gear",
                "pacscript_path": "packages/gear/demo/demo.pacscript",
                "pacscript_sha256": pacscript_digest
            },
            "source": {
                "kind": "git",
                "git_url": "https://example.invalid/demo.git",
                "revision": commit,
                "subdirectory": null
            },
            "target": {
                "architecture": "x86_64",
                "target_triple": "x86_64-linux-gnu",
                "abi": "gnu",
                "cpu_min": null,
                "gpu_min": null,
                "qualification": "declared"
            },
            "backend": {"name": "pacstall", "version": "1.0", "package_format": "deb"},
            "admission": {
                "decision": "admitted",
                "policy_revision": "fixture-policy-1",
                "evidence": ["fixture-evidence"]
            }
        });
        fs::write(&admission_path, serde_json::to_vec(&admission).unwrap()).unwrap();
        let options = BdfsJobOptions {
            job_id: "demo-fixture-001".into(),
            recipe_id: "rust-cargo".into(),
            recipe_version: "1.0.0".into(),
            recipe_sha256: "d".repeat(64),
            toolchain_name: "rustc".into(),
            toolchain_version: "1.84.1".into(),
            toolchain_sha256: "e".repeat(64),
            os: "linux".into(),
            libc: "glibc".into(),
            timeout_seconds: 3600,
            memory_mb: 4096,
            disk_mb: 8192,
        };
        (admission_path, release_dir, options)
    }

    #[test]
    fn bdfs_job_export_binds_verified_release_and_admission_without_authorizing_execution() {
        let temp = tempfile::tempdir().unwrap();
        let (admission, release, options) = bdfs_job_fixture(temp.path());
        let job = create_bdfs_job(&admission, &release, &options).unwrap();
        assert_eq!(job["mode"], "fake-builder-contract");
        assert!(!job["execution_authorized"].as_bool().unwrap());
        assert_eq!(job["source"]["commit"], "b".repeat(40));
        assert_eq!(job["target"]["triple"], "x86_64-linux-gnu");
        assert_eq!(job["toolchain"]["name"], "rustc");
        let manifest_bytes = fs::read(release.join("arpe-release.json")).unwrap();
        assert_eq!(
            job["source"]["source_manifest_sha256"],
            format!("{:x}", Sha256::digest(&manifest_bytes))
        );
    }

    #[test]
    fn bdfs_job_export_rejects_admission_source_and_target_drift() {
        let temp = tempfile::tempdir().unwrap();
        let (admission, release, options) = bdfs_job_fixture(temp.path());
        let mut record: serde_json::Value =
            serde_json::from_slice(&fs::read(&admission).unwrap()).unwrap();
        record["source"]["revision"] = serde_json::Value::String("a".repeat(40));
        fs::write(&admission, serde_json::to_vec(&record).unwrap()).unwrap();
        assert!(create_bdfs_job(&admission, &release, &options)
            .unwrap_err()
            .contains("immutable admitted Git revision"));
        record["source"]["revision"] = serde_json::Value::String("b".repeat(40));
        record["target"]["target_triple"] = serde_json::Value::String("aarch64-linux-gnu".into());
        fs::write(&admission, serde_json::to_vec(&record).unwrap()).unwrap();
        assert!(create_bdfs_job(&admission, &release, &options).is_err());

        record["target"]["target_triple"] = serde_json::Value::String("x86_64-linux-gnu".into());
        record["target"]["cpu_min"] = serde_json::Value::String("x86-64-v2".into());
        fs::write(&admission, serde_json::to_vec(&record).unwrap()).unwrap();
        assert!(create_bdfs_job(&admission, &release, &options)
            .unwrap_err()
            .contains("cannot preserve KPort target.cpu_min"));

        record["target"]["cpu_min"] = serde_json::Value::Null;
        record["target"]["qualification"] = serde_json::Value::String("native_tested".into());
        fs::write(&admission, serde_json::to_vec(&record).unwrap()).unwrap();
        assert!(create_bdfs_job(&admission, &release, &options).is_err());
    }

    #[test]
    fn bdfs_job_export_rejects_ssh_url_usernames_not_accepted_by_bdfs_v1() {
        let temp = tempfile::tempdir().unwrap();
        let (admission, release, options) = bdfs_job_fixture(temp.path());
        let mut record: serde_json::Value =
            serde_json::from_slice(&fs::read(&admission).unwrap()).unwrap();
        record["source"]["git_url"] =
            serde_json::Value::String("ssh://git@example.invalid/demo.git".into());
        fs::write(&admission, serde_json::to_vec(&record).unwrap()).unwrap();

        let manifest_path = release.join("arpe-release.json");
        let mut manifest: ReleaseManifest =
            serde_json::from_slice(&fs::read(&manifest_path).unwrap()).unwrap();
        manifest.source_url = "ssh://git@example.invalid/demo.git".into();
        fs::write(&manifest_path, serde_json::to_vec(&manifest).unwrap()).unwrap();

        assert!(create_bdfs_job(&admission, &release, &options)
            .unwrap_err()
            .contains("BDFS job v1 rejects URL usernames"));
    }

    #[test]
    fn bdfs_job_export_rejects_invalid_digests_and_resource_bounds() {
        let temp = tempfile::tempdir().unwrap();
        let (admission, release, mut options) = bdfs_job_fixture(temp.path());
        options.recipe_sha256 = "mutable".into();
        assert!(validate_bdfs_job_options(&options).is_err());
        options.recipe_sha256 = "d".repeat(64);
        options.timeout_seconds = 86_401;
        assert!(validate_bdfs_job_options(&options).is_err());
    }

    #[test]
    fn bdfs_job_output_never_overwrites_an_existing_file() {
        let temp = tempfile::tempdir().unwrap();
        let output = temp.path().join("job.json");
        fs::write(&output, b"preserve").unwrap();
        assert!(write_new_file(&output, b"replace").is_err());
        assert_eq!(fs::read(output).unwrap(), b"preserve");
    }

    #[test]
    fn release_verification_detects_mutation_and_extra_files() {
        let dir = tempfile::tempdir().unwrap();
        fs::write(dir.path().join("payload.txt"), "original").unwrap();
        let files = collect_files(dir.path(), false).unwrap();
        let manifest = ReleaseManifest {
            schema_version: 1,
            engine: "KPort ARPE".into(),
            package: "fixture".into(),
            source_url: "https://example.invalid/fixture.git".into(),
            requested_revision: "v1".into(),
            resolved_commit: "0123456789012345678901234567890123456789".into(),
            resolved_tree: "abcdef0123456789abcdef0123456789abcdef01".into(),
            namespace_path: "packages/fixture".into(),
            files,
        };
        fs::write(
            dir.path().join("arpe-release.json"),
            serde_json::to_vec_pretty(&manifest).unwrap(),
        )
        .unwrap();
        assert!(verify_release(dir.path()).is_ok());
        fs::write(dir.path().join("payload.txt"), "modified").unwrap();
        assert!(verify_release(dir.path()).is_err());
        fs::write(dir.path().join("payload.txt"), "original").unwrap();
        fs::write(dir.path().join("unexpected.txt"), "extra").unwrap();
        assert!(verify_release(dir.path()).is_err());
    }
}

#[test]
fn imports_local_git_source_into_versioned_namespace() {
    let temp = tempfile::tempdir().unwrap();
    let source_dir = temp.path().join("source");
    let namespace = temp.path().join("namespace");
    fs::create_dir_all(&source_dir).unwrap();
    fs::create_dir_all(&namespace).unwrap();
    git(["init", "--quiet"], Some(&source_dir)).unwrap();
    git(
        ["config", "user.email", "arpe-test@example.invalid"],
        Some(&source_dir),
    )
    .unwrap();
    git(["config", "user.name", "ARPE Test"], Some(&source_dir)).unwrap();
    fs::write(source_dir.join("payload.txt"), "fixture release").unwrap();
    git(["add", "payload.txt"], Some(&source_dir)).unwrap();
    git(["commit", "--quiet", "-m", "fixture"], Some(&source_dir)).unwrap();
    git(["tag", "v1.0.0"], Some(&source_dir)).unwrap();

    let source_url = url::Url::from_directory_path(&source_dir)
        .unwrap()
        .to_string();
    let commit = git(["rev-parse", "HEAD"], Some(&source_dir))
        .unwrap()
        .trim()
        .to_string();
    let tree = git(["rev-parse", "HEAD^{tree}"], Some(&source_dir))
        .unwrap()
        .trim()
        .to_string();
    import_source(&source_url, "v1.0.0", "fixture", &namespace, None).unwrap();

    let release_dir = namespace.join("packages").join("fixture").join(commit);
    assert!(release_dir.join("payload.txt").is_file());
    assert!(release_dir.join("arpe-release.json").is_file());
    let manifest: ReleaseManifest =
        serde_json::from_slice(&fs::read(release_dir.join("arpe-release.json")).unwrap()).unwrap();
    assert_eq!(manifest.resolved_tree, tree);
    assert!(verify_release(&release_dir).is_ok());
}
