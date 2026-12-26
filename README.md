# 🤖 Premium Telegram Bot — Ultimate Edition

Fully-featured Telegram bot ready for **Railway** deployment.

## ✨ Features
- 🔐 Join verification (Main + Group + Backup)
- 🌐 28 Languages
- 📱 NUMBER INFORMATION (pre-configured)
- 🆘 HELP & SUPPORT (@saifali2123 / @saifali12478)
- ➕ ADD NEW BUTTON (dynamic, no code change)
- 🔁 CHANGE API (admin panel)
- 📢 BROADCAST with rate-limit handling
- 🚫 BAN / UNBAN users
- 🧹 Auto promo/developer/owner removal
- 💎 Ultra-premium boxed UI

## 🚀 Railway Deploy Steps

1. Push these files to a GitHub repo (private)
2. Railway → New Project → Deploy from GitHub
3. Set **Environment Variables** (see `.env.example`)
4. Attach **Volume** → mount path `/data`
5. Deploy → check Logs for `✅ Bot running`

### Environment Variables

| Variable | Value |
|----------|-------|
| `BOT_TOKEN` | Your bot token |
| `ADMIN_ID` | `8248049273` |
| `MAIN_CHANNEL_ID` | `-100...` (from @userinfobot) |
| `BACKUP_CHANNEL_ID` | `-100...` |
| `GROUP_ID` | `@numtoinfosaifalihff` |
| `DATABASE_DIR` | `/data` |
| `DB_PATH` | `/data/bot.db` |

### Volume
- Mount path: `/data` (1 GB)

## 🧪 Test
1. `/start` → join channels → language
2. Tap **📱 NUMBER INFORMATION** → `6266446069`
3. `/admin` → try all 5 admin buttons

## 🔒 Security
- Bot token via env var only
- Admin ID guard
- HTTPS-only API URLs
- SSRF protection
- Promo fields auto-stripped recursively
