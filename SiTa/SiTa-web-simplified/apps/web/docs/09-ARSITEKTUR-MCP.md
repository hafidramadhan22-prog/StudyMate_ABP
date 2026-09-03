# Arsitektur MCP SiTa

## Tujuan

MCP adalah adapter terstandar untuk memberi agent/LLM akses terkontrol ke use case SiTa. MCP bukan chatbot di website dan bukan database baru. Website, bot Telegram, REST API, dan MCP memakai model serta service yang sama.

```mermaid
flowchart LR
    HOST[Hermes atau MCP Host] --> MCP[SiTa MCP Server]
    MCP --> UC[Domain Service SiTa]
    WEB[Website] --> API[REST API]
    TG[Telegram Webhook] --> UC
    API --> UC
    UC --> DB[(PostgreSQL atau SQLite)]
    UC --> OUT[(Outbox Telegram)]
```

## Tools yang tersedia

| Tool | Sifat | Fungsi |
|---|---|---|
| `cari_dosen` | baca | Mencari nama, email, atau kode dosen. |
| `lihat_availability` | baca | Membaca pola dan override availability. |
| `lihat_meeting_saya` | baca | Membaca meeting milik actor MCP. |
| `buat_meeting` | tulis | Membuat meeting setelah detail dikonfirmasi. |
| `respons_undangan` | tulis | Menerima atau menolak undangan actor MCP. |

Actor ditentukan oleh `SITA_MCP_ACTOR_EMAIL` dan harus menunjuk akun aktif. Tool tidak menerima parameter role atau user ID bebas sehingga client tidak dapat mengaku sebagai pengguna lain.

## Transport dan keamanan

Transport default adalah `stdio`, sesuai untuk pemakaian lokal dengan Hermes/MCP Inspector. Streamable HTTP tersedia pada `/mcp`, tetapi Docker hanya memublikasikannya pada loopback `127.0.0.1:8001`. Jika hendak dibuka ke jaringan, wajib tambahkan autentikasi reverse proxy, TLS, pembatasan origin, rate limit, dan pemetaan identitas per client; actor environment tunggal tidak cukup untuk deployment multi-user.

Operasi tulis harus meminta konfirmasi pengguna pada MCP host. Validasi peserta, role, status undangan, audit, dan outbox tetap dijalankan di domain service backend.

## Menjalankan

```powershell
cd apps/web-api
$env:SITA_MCP_ACTOR_EMAIL="dosen.demo@telkomuniversity.ac.id"
python -m app.mcp_server
```

Untuk HTTP lokal:

```powershell
$env:SITA_MCP_TRANSPORT="streamable-http"
python -m app.mcp_server
```
