# Video Production & Upload Checklist

- [ ] Configure `.env` with `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` (Sandbox only), and optional `GEMINI_API_KEY`.
- [ ] Verify PayPal Sandbox **Personal Buyer** test account credentials at `developer.paypal.com/dashboard/accounts`.
- [ ] Run `.\backend\.venv\Scripts\python.exe scripts\seed_demo.py --reset` before recording for a clean Arena state.
- [ ] Record screen at `1920×1080` (or `1280×720`) with crisp browser zoom (`100%`–`110%`) and Presentation Mode enabled in `/arena`.
- [ ] Verify clearly visible **"PayPal Sandbox"** / **"FIXTURE MODE"** or **"LIVE AI"** badges in footage.
- [ ] Do not include any copyrighted background music or sensitive credentials on screen (mask `.env`!).
- [ ] Verify total runtime is **under 3:00** (target ~2:40).
- [ ] Upload to YouTube as **Public** (or Unlisted if permitted, Public recommended per rules) and paste URL into Devpost submission.
