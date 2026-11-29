mod audit;
mod jobs;
mod models;
mod policy;
mod proc_sys;
mod pty;
mod vfs;
mod watcher;

use std::collections::VecDeque;
use std::convert::Infallible;
use std::fs;
use std::net::SocketAddr;
use std::path::PathBuf;
use std::sync::{Arc, Mutex, RwLock};
use std::time::Duration;

use axum::extract::{Path as AxumPath, Query, State, WebSocketUpgrade};
use axum::http::StatusCode;
use axum::response::sse::{Event, KeepAlive, Sse};
use axum::response::IntoResponse;
use axum::routing::{get, post};
use axum::{Json, Router};
use chrono::Utc;
use serde::Deserialize;
use serde_json::{json, Value};
use tokio::sync::broadcast;
use tokio_stream::wrappers::BroadcastStream;
use tokio_stream::StreamExt;
use tower_http::cors::{Any, CorsLayer};
use uuid::Uuid;

use crate::audit::AuditLog;
use crate::jobs::JobManager;
use crate::models::{Actor, OsEvent, PermissionMode};
use crate::policy::{check_fs_read, check_fs_write, check_shell_exec, PolicyDecision};
use crate::proc_sys::ProcMonitor;
use crate::vfs::VfsEngine;

pub struct AppState {
    pub vfs: VfsEngine,
    pub jobs: JobManager,
    pub proc_mon: ProcMonitor,
    pub audit: AuditLog,
    pub permission_mode: RwLock<PermissionMode>,
    pub mode_file: PathBuf,
    pub event_tx: broadcast::Sender<OsEvent>,
    pub event_history: Mutex<VecDeque<OsEvent>>,
}

impl AppState {
    pub fn emit_event(
        &self,
        kind: impl Into<String>,
        actor: Actor,
        path: Option<String>,
        summary: impl Into<String>,
        data: Value,
    ) -> OsEvent {
        let ev = OsEvent {
            id: format!("ev_{}", &Uuid::new_v4().simple().to_string()[..12]),
            timestamp: Utc::now(),
            kind: kind.into(),
            actor,
            path,
            summary: summary.into(),
            data,
        };
        {
            let mut h = self.event_history.lock().expect("event history mutex");
            h.push_back(ev.clone());
            while h.len() > 400 {
                h.pop_front();
            }
        }
        let _ = self.event_tx.send(ev.clone());
        ev
    }

    pub fn current_mode(&self) -> PermissionMode {
        *self.permission_mode.read().expect("mode rwlock")
    }
}

fn json_err(status: StatusCode, code: &str, message: impl Into<String>) -> (StatusCode, Json<Value>) {
    (
        status,
        Json(json!({ "error": { "code": code, "message": message.into() } })),
    )
}

fn policy_rejection(
    state: &AppState,
    actor: Actor,
    action: &str,
    target: &str,
    decision: PolicyDecision,
) -> Option<(StatusCode, Json<Value>)> {
    let mode = state.current_mode();
    match decision {
        PolicyDecision::Allow => None,
        PolicyDecision::RequireApproval(reason) => {
            state.audit.append(actor, mode, action, target, "REQUIRE_APPROVAL", json!({ "reason": reason }));
            Some((
                StatusCode::ACCEPTED,
                Json(json!({
                    "status": "approval_required",
                    "permission_mode": mode,
                    "action": action,
                    "target": target,
                    "reason": reason
                })),
            ))
        }
        PolicyDecision::Deny(reason) => {
            state.audit.append(actor, mode, action, target, "DENIED", json!({ "reason": reason }));
            Some(json_err(StatusCode::FORBIDDEN, "PERMISSION_DENIED", reason))
        }
    }
}

// ---------------- Handlers ----------------

async fn health(State(state): State<Arc<AppState>>) -> Json<Value> {
    let metrics = state
        .proc_mon
        .metrics(&state.vfs.home_dir, &state.vfs.sandbox_dir);
    Json(json!({
        "status": "ok",
        "service": "ciel-sysd",
        "version": env!("CARGO_PKG_VERSION"),
        "permission_mode": state.current_mode(),
        "home_dir": metrics.home_dir,
        "sandbox_dir": metrics.sandbox_dir,
        "hostname": metrics.hostname,
        "os_name": metrics.os_name,
        "kernel_version": metrics.kernel_version,
    }))
}

async fn get_permission(State(state): State<Arc<AppState>>) -> Json<Value> {
    Json(json!({
        "mode": state.current_mode(),
        "sandbox_dir": state.vfs.sandbox_dir.to_string_lossy(),
        "home_dir": state.vfs.home_dir.to_string_lossy(),
    }))
}

#[derive(Deserialize)]
struct SetPermissionReq {
    mode: PermissionMode,
}

async fn set_permission(
    State(state): State<Arc<AppState>>,
    Json(req): Json<SetPermissionReq>,
) -> Json<Value> {
    let prev = state.current_mode();
    *state.permission_mode.write().expect("mode write") = req.mode;
    let _ = fs::write(
        &state.mode_file,
        serde_json::to_string(&req.mode).unwrap_or_else(|_| "\"sandbox\"".into()),
    );
    state.audit.append(
        Actor::User,
        req.mode,
        "permission.change",
        "ai_gate",
        "OK",
        json!({ "from": prev, "to": req.mode }),
    );
    state.emit_event(
        "permission_changed",
        Actor::User,
        None,
        format!("AI permission switched to {:?}", req.mode),
        json!({ "from": prev, "to": req.mode }),
    );
    Json(json!({ "mode": req.mode, "previous": prev }))
}

#[derive(Deserialize)]
struct ListQuery {
    path: Option<String>,
    recursive: Option<bool>,
    limit: Option<usize>,
    actor: Option<Actor>,
}

async fn fs_list(
    State(state): State<Arc<AppState>>,
    Query(q): Query<ListQuery>,
) -> impl IntoResponse {
    let actor = q.actor.unwrap_or(Actor::User);
    let target = state.vfs.resolve_path(q.path.as_deref().unwrap_or("~"));
    let dec = check_fs_read(actor, state.current_mode(), &target, &state.vfs.home_dir);
    if let Some(rej) = policy_rejection(&state, actor, "fs.list", &target.to_string_lossy(), dec) {
        return rej.into_response();
    }
    match state
        .vfs
        .list_dir(&target, q.recursive.unwrap_or(false), q.limit.unwrap_or(500))
    {
        Ok(entries) => Json(json!({
            "path": target.to_string_lossy(),
            "parent": target.parent().map(|p| p.to_string_lossy().to_string()),
            "count": entries.len(),
            "entries": entries,
        }))
        .into_response(),
        Err(e) => json_err(StatusCode::BAD_REQUEST, "FS_LIST_ERROR", e.to_string()).into_response(),
    }
}

#[derive(Deserialize)]
struct ReadQuery {
    path: String,
    max_bytes: Option<usize>,
    actor: Option<Actor>,
}

async fn fs_read(
    State(state): State<Arc<AppState>>,
    Query(q): Query<ReadQuery>,
) -> impl IntoResponse {
    let actor = q.actor.unwrap_or(Actor::User);
    let target = state.vfs.resolve_path(&q.path);
    let dec = check_fs_read(actor, state.current_mode(), &target, &state.vfs.home_dir);
    if let Some(rej) = policy_rejection(&state, actor, "fs.read", &target.to_string_lossy(), dec) {
        return rej.into_response();
    }
    match state.vfs.read_file(&target, q.max_bytes.unwrap_or(512 * 1024)) {
        Ok((content, size_bytes, truncated)) => Json(json!({
            "path": target.to_string_lossy(),
            "content": content,
            "size_bytes": size_bytes,
            "truncated": truncated,
        }))
        .into_response(),
        Err(e) => json_err(StatusCode::NOT_FOUND, "FS_READ_ERROR", e.to_string()).into_response(),
    }
}

#[derive(Deserialize)]
struct WriteReq {
    path: String,
    content: String,
    #[serde(default)]
    actor: Actor,
    #[serde(default)]
    approved: bool,
}

async fn fs_write(
    State(state): State<Arc<AppState>>,
    Json(req): Json<WriteReq>,
) -> impl IntoResponse {
    let target = state.vfs.resolve_path(&req.path);
    let effective_actor = if req.approved { Actor::User } else { req.actor };
    let dec = check_fs_write(
        effective_actor,
        state.current_mode(),
        &target,
        &state.vfs.sandbox_dir,
    );
    if let Some(rej) = policy_rejection(&state, req.actor, "fs.write", &target.to_string_lossy(), dec) {
        return rej.into_response();
    }
    match state.vfs.write_file(&target, &req.content, req.actor) {
        Ok(undo) => {
            state.audit.append(
                req.actor,
                state.current_mode(),
                "fs.write",
                &undo.path,
                "OK",
                json!({ "undo_id": undo.id, "bytes": req.content.len() }),
            );
            state.emit_event(
                "file_saved",
                req.actor,
                Some(undo.path.clone()),
                format!("Saved {}", undo.path),
                json!({ "undo_id": undo.id, "bytes": req.content.len() }),
            );
            Json(json!({ "status": "ok", "path": undo.path, "undo": undo })).into_response()
        }
        Err(e) => json_err(StatusCode::BAD_REQUEST, "FS_WRITE_ERROR", e.to_string()).into_response(),
    }
}

#[derive(Deserialize)]
struct PatchReq {
    path: String,
    target: String,
    replacement: String,
    #[serde(default)]
    actor: Actor,
    #[serde(default)]
    approved: bool,
}

async fn fs_patch(
    State(state): State<Arc<AppState>>,
    Json(req): Json<PatchReq>,
) -> impl IntoResponse {
    let target = state.vfs.resolve_path(&req.path);
    let effective_actor = if req.approved { Actor::User } else { req.actor };
    let dec = check_fs_write(
        effective_actor,
        state.current_mode(),
        &target,
        &state.vfs.sandbox_dir,
    );
    if let Some(rej) = policy_rejection(&state, req.actor, "fs.patch", &target.to_string_lossy(), dec) {
        return rej.into_response();
    }
    match state
        .vfs
        .patch_file(&target, &req.target, &req.replacement, req.actor)
    {
        Ok(undo) => {
            state.audit.append(
                req.actor,
                state.current_mode(),
                "fs.patch",
                &undo.path,
                "OK",
                json!({ "undo_id": undo.id }),
            );
            state.emit_event(
                "file_saved",
                req.actor,
                Some(undo.path.clone()),
                format!("Patched {}", undo.path),
                json!({ "undo_id": undo.id, "patched": true }),
            );
            Json(json!({ "status": "ok", "path": undo.path, "undo": undo })).into_response()
        }
        Err(e) => json_err(StatusCode::BAD_REQUEST, "FS_PATCH_ERROR", e).into_response(),
    }
}

#[derive(Deserialize)]
struct MkdirReq {
    path: String,
    #[serde(default)]
    actor: Actor,
    #[serde(default)]
    approved: bool,
}

async fn fs_mkdir(
    State(state): State<Arc<AppState>>,
    Json(req): Json<MkdirReq>,
) -> impl IntoResponse {
    let target = state.vfs.resolve_path(&req.path);
    let effective_actor = if req.approved { Actor::User } else { req.actor };
    let dec = check_fs_write(
        effective_actor,
        state.current_mode(),
        &target,
        &state.vfs.sandbox_dir,
    );
    if let Some(rej) = policy_rejection(&state, req.actor, "fs.mkdir", &target.to_string_lossy(), dec) {
        return rej.into_response();
    }
    match state.vfs.create_dir(&target, req.actor) {
        Ok(undo) => {
            state.audit.append(
                req.actor,
                state.current_mode(),
                "fs.mkdir",
                &undo.path,
                "OK",
                json!({ "undo_id": undo.id }),
            );
            Json(json!({ "status": "ok", "path": undo.path, "undo": undo })).into_response()
        }
        Err(e) => json_err(StatusCode::BAD_REQUEST, "FS_MKDIR_ERROR", e.to_string()).into_response(),
    }
}

#[derive(Deserialize)]
struct MoveReq {
    src: String,
    dst: String,
    #[serde(default)]
    actor: Actor,
    #[serde(default)]
    approved: bool,
}

async fn fs_move(
    State(state): State<Arc<AppState>>,
    Json(req): Json<MoveReq>,
) -> impl IntoResponse {
    let src = state.vfs.resolve_path(&req.src);
    let dst = state.vfs.resolve_path(&req.dst);
    let effective_actor = if req.approved { Actor::User } else { req.actor };
    for p in [&src, &dst] {
        let dec = check_fs_write(
            effective_actor,
            state.current_mode(),
            p,
            &state.vfs.sandbox_dir,
        );
        if let Some(rej) = policy_rejection(&state, req.actor, "fs.move", &p.to_string_lossy(), dec) {
            return rej.into_response();
        }
    }
    match state.vfs.move_path(&src, &dst, req.actor) {
        Ok(undo) => {
            state.audit.append(
                req.actor,
                state.current_mode(),
                "fs.move",
                &format!("{} -> {}", src.display(), dst.display()),
                "OK",
                json!({ "undo_id": undo.id }),
            );
            state.emit_event(
                "fs_moved",
                req.actor,
                Some(dst.to_string_lossy().to_string()),
                format!("Moved {} -> {}", src.display(), dst.display()),
                json!({
                    "src": src.to_string_lossy(),
                    "dst": dst.to_string_lossy(),
                    "undo_id": undo.id
                }),
            );
            Json(json!({ "status": "ok", "undo": undo })).into_response()
        }
        Err(e) => json_err(StatusCode::BAD_REQUEST, "FS_MOVE_ERROR", e.to_string()).into_response(),
    }
}

#[derive(Deserialize)]
struct DeleteReq {
    path: String,
    #[serde(default)]
    actor: Actor,
    #[serde(default)]
    approved: bool,
}

async fn fs_delete(
    State(state): State<Arc<AppState>>,
    Json(req): Json<DeleteReq>,
) -> impl IntoResponse {
    let target = state.vfs.resolve_path(&req.path);
    let effective_actor = if req.approved { Actor::User } else { req.actor };
    let dec = check_fs_write(
        effective_actor,
        state.current_mode(),
        &target,
        &state.vfs.sandbox_dir,
    );
    if let Some(rej) = policy_rejection(&state, req.actor, "fs.delete", &target.to_string_lossy(), dec) {
        return rej.into_response();
    }
    match state.vfs.delete_path(&target, req.actor) {
        Ok(undo) => {
            state.audit.append(
                req.actor,
                state.current_mode(),
                "fs.delete",
                &undo.path,
                "OK",
                json!({ "undo_id": undo.id }),
            );
            state.emit_event(
                "fs_deleted",
                req.actor,
                Some(undo.path.clone()),
                format!("Deleted {}", undo.path),
                json!({ "undo_id": undo.id }),
            );
            Json(json!({ "status": "ok", "undo": undo })).into_response()
        }
        Err(e) => json_err(StatusCode::BAD_REQUEST, "FS_DELETE_ERROR", e.to_string()).into_response(),
    }
}

#[derive(Deserialize)]
struct SearchQuery {
    q: String,
    path: Option<String>,
    limit: Option<usize>,
    actor: Option<Actor>,
}

async fn fs_search(
    State(state): State<Arc<AppState>>,
    Query(q): Query<SearchQuery>,
) -> impl IntoResponse {
    let actor = q.actor.unwrap_or(Actor::User);
    let root = state.vfs.resolve_path(q.path.as_deref().unwrap_or("~"));
    let dec = check_fs_read(actor, state.current_mode(), &root, &state.vfs.home_dir);
    if let Some(rej) = policy_rejection(&state, actor, "fs.search", &root.to_string_lossy(), dec) {
        return rej.into_response();
    }
    let hits = state.vfs.search_files(&root, &q.q, q.limit.unwrap_or(40));
    Json(json!({ "query": q.q, "root": root.to_string_lossy(), "hits": hits })).into_response()
}

// ---------------- Undo Time-Machine ----------------

async fn list_undo(State(state): State<Arc<AppState>>) -> Json<Value> {
    Json(json!({ "items": state.vfs.list_undo(80) }))
}

async fn run_undo(
    State(state): State<Arc<AppState>>,
    AxumPath(undo_id): AxumPath<String>,
) -> impl IntoResponse {
    match state.vfs.execute_undo(&undo_id) {
        Ok(rec) => {
            state.audit.append(
                Actor::User,
                state.current_mode(),
                "tx.undo",
                &rec.path,
                "OK",
                json!({ "undo_id": rec.id, "kind": rec.kind }),
            );
            state.emit_event(
                "tx_undone",
                Actor::User,
                Some(rec.path.clone()),
                format!("Undid {}", rec.summary),
                json!({ "undo_id": rec.id, "original_actor": rec.actor, "summary": rec.summary }),
            );
            Json(json!({ "status": "ok", "undone": rec })).into_response()
        }
        Err(e) => json_err(StatusCode::BAD_REQUEST, "UNDO_ERROR", e).into_response(),
    }
}

// ---------------- Shell & Background Jobs ----------------

#[derive(Deserialize)]
struct ShellRunReq {
    command: String,
    cwd: Option<String>,
    #[serde(default)]
    background: bool,
    label: Option<String>,
    timeout_secs: Option<u64>,
    #[serde(default)]
    actor: Actor,
    #[serde(default)]
    approved: bool,
}

async fn shell_run(
    State(state): State<Arc<AppState>>,
    Json(req): Json<ShellRunReq>,
) -> impl IntoResponse {
    let cwd = state.vfs.resolve_path(req.cwd.as_deref().unwrap_or("~"));
    let effective_actor = if req.approved { Actor::User } else { req.actor };
    let dec = check_shell_exec(
        effective_actor,
        state.current_mode(),
        &req.command,
        &cwd,
        &state.vfs.sandbox_dir,
    );
    if let Some(rej) = policy_rejection(&state, req.actor, "shell.run", &req.command, dec) {
        return rej.into_response();
    }

    if req.background {
        let label = req
            .label
            .clone()
            .unwrap_or_else(|| req.command.chars().take(48).collect());
        let state_c = state.clone();
        match state
            .jobs
            .spawn_background(label, req.command.clone(), &cwd, req.actor, move |done| {
                state_c.emit_event(
                    "job_finished",
                    done.actor,
                    Some(done.cwd.clone()),
                    format!("Job '{}' finished (code={:?})", done.label, done.exit_code),
                    json!({ "job": done }),
                );
            })
            .await
        {
            Ok(job) => {
                state.audit.append(
                    req.actor,
                    state.current_mode(),
                    "job.spawn",
                    &job.command,
                    "STARTED",
                    json!({ "job_id": job.id, "pid": job.pid }),
                );
                state.emit_event(
                    "job_started",
                    req.actor,
                    Some(job.cwd.clone()),
                    format!("Started background job: {}", job.label),
                    json!({ "job": job }),
                );
                Json(json!({ "status": "ok", "background": true, "job": job })).into_response()
            }
            Err(e) => json_err(StatusCode::BAD_REQUEST, "JOB_SPAWN_ERROR", e).into_response(),
        }
    } else {
        match state
            .jobs
            .run_foreground(&req.command, &cwd, req.timeout_secs.unwrap_or(60))
            .await
        {
            Ok((exit_code, stdout, stderr)) => {
                state.audit.append(
                    req.actor,
                    state.current_mode(),
                    "shell.run",
                    &req.command,
                    if exit_code == 0 { "OK" } else { "NON_ZERO" },
                    json!({ "exit_code": exit_code, "cwd": cwd.to_string_lossy() }),
                );
                Json(json!({
                    "status": "ok",
                    "background": false,
                    "exit_code": exit_code,
                    "stdout": stdout,
                    "stderr": stderr,
                }))
                .into_response()
            }
            Err(e) => json_err(StatusCode::BAD_REQUEST, "SHELL_RUN_ERROR", e).into_response(),
        }
    }
}

async fn list_jobs(State(state): State<Arc<AppState>>) -> Json<Value> {
    Json(json!({ "jobs": state.jobs.list().await }))
}

async fn get_job(
    State(state): State<Arc<AppState>>,
    AxumPath(id): AxumPath<String>,
) -> impl IntoResponse {
    match state.jobs.get(&id).await {
        Some(j) => Json(json!({ "job": j })).into_response(),
        None => json_err(StatusCode::NOT_FOUND, "JOB_NOT_FOUND", "Job not found").into_response(),
    }
}

async fn stop_job(
    State(state): State<Arc<AppState>>,
    AxumPath(id): AxumPath<String>,
) -> impl IntoResponse {
    match state.jobs.stop(&id).await {
        Ok(j) => Json(json!({ "status": "ok", "job": j })).into_response(),
        Err(e) => json_err(StatusCode::BAD_REQUEST, "JOB_STOP_ERROR", e).into_response(),
    }
}

// ---------------- Real /proc System & Power ----------------

async fn system_metrics(State(state): State<Arc<AppState>>) -> Json<Value> {
    let m = state
        .proc_mon
        .metrics(&state.vfs.home_dir, &state.vfs.sandbox_dir);
    Json(serde_json::to_value(m).unwrap_or_default())
}

#[derive(Deserialize)]
struct ProcQuery {
    limit: Option<usize>,
}

async fn system_processes(
    State(state): State<Arc<AppState>>,
    Query(q): Query<ProcQuery>,
) -> Json<Value> {
    Json(json!({ "processes": state.proc_mon.processes(q.limit.unwrap_or(50)) }))
}

async fn kill_process(
    State(state): State<Arc<AppState>>,
    AxumPath(pid): AxumPath<u32>,
) -> impl IntoResponse {
    match state.proc_mon.kill_process(pid) {
        Ok(()) => {
            state.audit.append(
                Actor::User,
                state.current_mode(),
                "proc.kill",
                &pid.to_string(),
                "OK",
                json!({}),
            );
            Json(json!({ "status": "ok", "pid": pid })).into_response()
        }
        Err(e) => json_err(StatusCode::BAD_REQUEST, "PROC_KILL_ERROR", e).into_response(),
    }
}

#[derive(Deserialize)]
struct PowerReq {
    action: String,
}

async fn system_power(
    State(state): State<Arc<AppState>>,
    Json(req): Json<PowerReq>,
) -> impl IntoResponse {
    state.audit.append(
        Actor::User,
        state.current_mode(),
        "system.power",
        &req.action,
        "TRIGGERED",
        json!({}),
    );
    match state.proc_mon.power_action(&req.action) {
        Ok(msg) => Json(json!({ "status": "ok", "message": msg })).into_response(),
        Err(e) => json_err(StatusCode::BAD_REQUEST, "POWER_ERROR", e).into_response(),
    }
}

// ---------------- Events & Audit ----------------

#[derive(Deserialize)]
struct EmitEventReq {
    kind: String,
    #[serde(default)]
    actor: Actor,
    path: Option<String>,
    summary: String,
    #[serde(default)]
    data: Value,
}

async fn emit_event(
    State(state): State<Arc<AppState>>,
    Json(req): Json<EmitEventReq>,
) -> Json<Value> {
    let ev = state.emit_event(req.kind, req.actor, req.path, req.summary, req.data);
    Json(json!({ "status": "ok", "event": ev }))
}

async fn recent_events(State(state): State<Arc<AppState>>) -> Json<Value> {
    let h = state.event_history.lock().expect("event history");
    let items: Vec<_> = h.iter().rev().take(80).cloned().collect();
    Json(json!({ "events": items }))
}

async fn events_sse(
    State(state): State<Arc<AppState>>,
) -> Sse<impl tokio_stream::Stream<Item = Result<Event, Infallible>>> {
    let rx = state.event_tx.subscribe();
    let stream = BroadcastStream::new(rx).filter_map(|item| match item {
        Ok(ev) => {
            let data = serde_json::to_string(&ev).unwrap_or_else(|_| "{}".into());
            Some(Ok(Event::default().event("os_event").data(data)))
        }
        Err(_) => None,
    });
    Sse::new(stream).keep_alive(KeepAlive::new().interval(Duration::from_secs(15)))
}

async fn audit_list(State(state): State<Arc<AppState>>) -> Json<Value> {
    Json(json!({ "entries": state.audit.recent(150) }))
}

async fn audit_verify(State(state): State<Arc<AppState>>) -> Json<Value> {
    Json(serde_json::to_value(state.audit.verify()).unwrap_or_default())
}

// ---------------- Real Interactive PTY WebSocket ----------------

#[derive(Deserialize)]
struct PtyQuery {
    cwd: Option<String>,
    cols: Option<u16>,
    rows: Option<u16>,
}

async fn pty_ws(
    State(state): State<Arc<AppState>>,
    Query(q): Query<PtyQuery>,
    ws: WebSocketUpgrade,
) -> impl IntoResponse {
    let cwd = state.vfs.resolve_path(q.cwd.as_deref().unwrap_or("~"));
    let cols = q.cols.unwrap_or(100);
    let rows = q.rows.unwrap_or(28);
    ws.on_upgrade(move |socket| pty::handle_pty_ws(socket, cwd, cols, rows))
}

fn build_router(state: Arc<AppState>) -> Router {
    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods(Any)
        .allow_headers(Any);

    Router::new()
        .route("/v1/health", get(health))
        .route("/v1/permission", get(get_permission).post(set_permission))
        .route("/v1/fs/list", get(fs_list))
        .route("/v1/fs/read", get(fs_read))
        .route("/v1/fs/write", post(fs_write))
        .route("/v1/fs/patch", post(fs_patch))
        .route("/v1/fs/mkdir", post(fs_mkdir))
        .route("/v1/fs/move", post(fs_move))
        .route("/v1/fs/delete", post(fs_delete))
        .route("/v1/fs/search", get(fs_search))
        .route("/v1/undo", get(list_undo))
        .route("/v1/undo/:id", post(run_undo))
        .route("/v1/shell/run", post(shell_run))
        .route("/v1/jobs", get(list_jobs))
        .route("/v1/jobs/:id", get(get_job))
        .route("/v1/jobs/:id/stop", post(stop_job))
        .route("/v1/system/metrics", get(system_metrics))
        .route("/v1/system/processes", get(system_processes))
        .route("/v1/system/processes/:pid/kill", post(kill_process))
        .route("/v1/system/power", post(system_power))
        .route("/v1/events", get(recent_events))
        .route("/v1/events/emit", post(emit_event))
        .route("/v1/events/stream", get(events_sse))
        .route("/v1/audit", get(audit_list))
        .route("/v1/audit/verify", get(audit_verify))
        .route("/ws/pty", get(pty_ws))
        .layer(cors)
        .with_state(state)
}

#[tokio::main]
async fn main() {
    tracing_subscriber::fmt()
        .with_env_filter(
            std::env::var("RUST_LOG").unwrap_or_else(|_| "ciel_sysd=info,warn".into()),
        )
        .init();

    let host = std::env::var("CIEL_SYSD_HOST").unwrap_or_else(|_| "0.0.0.0".into());
    let port: u16 = std::env::var("CIEL_SYSD_PORT")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(9001);

    let default_home = std::env::var("HOME")
        .or_else(|_| std::env::var("USERPROFILE"))
        .unwrap_or_else(|_| ".".into());
    let home_dir = PathBuf::from(
        std::env::var("CIEL_HOME_DIR").unwrap_or_else(|_| default_home),
    );
    let state_dir = PathBuf::from(
        std::env::var("CIEL_STATE_DIR")
            .unwrap_or_else(|_| home_dir.join(".ciel_state").to_string_lossy().to_string()),
    );

    let vfs = VfsEngine::new(home_dir.clone(), &state_dir).expect("Failed to initialize VFS");
    let audit = AuditLog::open(&state_dir).expect("Failed to open audit log");
    let mode_file = state_dir.join("permission_mode.json");
    let saved_mode: PermissionMode = fs::read_to_string(&mode_file)
        .ok()
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or(PermissionMode::Sandbox);

    let (event_tx, _) = broadcast::channel(256);
    let state = Arc::new(AppState {
        vfs,
        jobs: JobManager::new(),
        proc_mon: ProcMonitor::new(),
        audit,
        permission_mode: RwLock::new(saved_mode),
        mode_file,
        event_tx,
        event_history: Mutex::new(VecDeque::new()),
    });

    // Launch real OS filesystem watcher (inotify on Linux)
    let state_w = state.clone();
    watcher::spawn_fs_watcher(home_dir.clone(), move |kind, actor, path, summary, data| {
        state_w.emit_event(kind, actor, path, summary, data);
    });

    state.audit.append(
        Actor::User,
        saved_mode,
        "sysd.boot",
        home_dir.to_string_lossy().to_string(),
        "ONLINE",
        json!({ "port": port }),
    );

    let app = build_router(state);
    let addr: SocketAddr = format!("{host}:{port}").parse().expect("valid bind addr");
    tracing::info!("ciel-sysd listening on http://{addr} (home={})", home_dir.display());
    let listener = tokio::net::TcpListener::bind(addr).await.expect("bind port");
    axum::serve(listener, app).await.expect("serve sysd");
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    #[test]
    fn permission_gate_enforces_off_sandbox_full_and_guardrails() {
        let tmp = TempDir::new().unwrap();
        let home = tmp.path().to_path_buf();
        let sandbox = home.join("Sandbox");
        let outside = home.join("Projects/app.py");
        let inside = sandbox.join("draft.py");

        assert!(matches!(
            check_fs_write(Actor::Ai, PermissionMode::Off, &inside, &sandbox),
            PolicyDecision::Deny(_)
        ));
        assert_eq!(
            check_fs_write(Actor::Ai, PermissionMode::Sandbox, &inside, &sandbox),
            PolicyDecision::Allow
        );
        assert!(matches!(
            check_fs_write(Actor::Ai, PermissionMode::Sandbox, &outside, &sandbox),
            PolicyDecision::RequireApproval(_)
        ));
        assert_eq!(
            check_fs_write(Actor::Ai, PermissionMode::Full, &outside, &sandbox),
            PolicyDecision::Allow
        );
        // Anti-destruction hard guardrail even in Full mode
        assert!(matches!(
            check_shell_exec(Actor::Ai, PermissionMode::Full, "rm -rf /", &home, &sandbox),
            PolicyDecision::Deny(_)
        ));
        assert_eq!(
            check_shell_exec(Actor::Ai, PermissionMode::Full, "pip install humanize", &home, &sandbox),
            PolicyDecision::Allow
        );
    }

    #[test]
    fn vfs_cow_undo_restores_write_move_and_delete() {
        let tmp = TempDir::new().unwrap();
        let home = tmp.path().join("home");
        let state = tmp.path().join("state");
        let vfs = VfsEngine::new(home.clone(), &state).unwrap();

        let f = home.join("Projects/demo.py");
        let u1 = vfs.write_file(&f, "print(1)\n", Actor::Ai).unwrap();
        assert_eq!(fs::read_to_string(&f).unwrap(), "print(1)\n");

        let u2 = vfs.patch_file(&f, "1", "42", Actor::Ai).unwrap();
        assert_eq!(fs::read_to_string(&f).unwrap(), "print(42)\n");

        // Undo patch -> restores print(1)
        vfs.execute_undo(&u2.id).unwrap();
        assert_eq!(fs::read_to_string(&f).unwrap(), "print(1)\n");

        // Move and undo move
        let moved = home.join("Documents/demo.py");
        let u3 = vfs.move_path(&f, &moved, Actor::Ai).unwrap();
        assert!(moved.is_file() && !f.exists());
        vfs.execute_undo(&u3.id).unwrap();
        assert!(f.is_file() && !moved.exists());

        // Undo initial create -> removes file
        vfs.execute_undo(&u1.id).unwrap();
        assert!(!f.exists());
    }

    #[test]
    fn audit_log_hash_chain_verifies_after_reload() {
        let tmp = TempDir::new().unwrap();
        {
            let log = AuditLog::open(tmp.path()).unwrap();
            log.append(Actor::User, PermissionMode::Sandbox, "sysd.boot", "/", "OK", json!({ "v": 1.2345 }));
            log.append(Actor::Ai, PermissionMode::Full, "shell.run", "pip install httpx", "OK", json!({ "code": 0 }));
            let ver = log.verify();
            assert!(ver.valid && ver.total == 2);
        }
        let reloaded = AuditLog::open(tmp.path()).unwrap();
        let ver = reloaded.verify();
        assert!(ver.valid && ver.total == 2);
    }
}
