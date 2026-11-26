# Pinterest Fashion Trends → Slack (example)

> **Example project.** It shows how to build a weekly trend-briefing agent with the Pinterest
> Trends API, Claude and Slack. It ships with no real data and no credentials. Bring your own keys.

Every week the agent:

1. Pulls Pinterest's **growing, monthly, yearly and seasonal** top-50 trend lists for one region
   (default: France, `FR`) in **women's fashion** and **men's fashion**.
2. Computes the signals: week / month / quarter / year-over-year change, what's new or dropped
   since last week, a seasonal outlook based on last year's pattern, and Pinterest's own forecast
   where one exists (US only).
3. Has Claude write a short briefing with **rising, falling, monthly, quarterly and predicted-to-rise
   trends**, grouping near-duplicate keywords and adding English glosses to French ones.
4. Posts the briefing to Slack and saves a snapshot for next week's comparison.

## Try it without any API keys

You need Python 3.10 or newer. This command uses synthetic data and prints the Slack message
instead of posting it. It still needs a Claude key for the writing step.

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```
```bash
cp .env.example .env   # add ANTHROPIC_API_KEY
```
```bash
python -m trends_agent.main --sample --dry-run --no-save
```

## Run it on real data

| What | Where |
|---|---|
| Pinterest app (business account, `user_accounts:read` scope) | <https://developers.pinterest.com/apps/> |
| Claude API key | <https://platform.claude.com/> |
| Slack incoming webhook | <https://api.slack.com/messaging/webhooks> |

1. Fill in `.env` (see `.env.example`).
2. Register the redirect URI `http://localhost:8085/callback` on your Pinterest app, then run
   `python -m trends_agent.get_refresh_token`. It saves a refresh token that lasts a year.
3. Run `python -m trends_agent.main --dry-run` to preview the message, then
   `python -m trends_agent.main` to post it.

## Schedule it (GitHub Actions)

1. Fork or copy this repo. Make it **private** if your snapshots shouldn't be public.
2. Add these repository secrets: `ANTHROPIC_API_KEY`, `SLACK_WEBHOOK_URL`, `PINTEREST_APP_ID`,
   `PINTEREST_APP_SECRET`, `PINTEREST_REFRESH_TOKEN`.
3. Uncomment the `schedule` block in `.github/workflows/weekly-trends.yml`. By default it runs every
   Monday at 07:00 UTC.

## Customise

- **Region:** `PINTEREST_REGION` (`US`, `FR`, `DE`, `GB+IE`, …)
- **Report language:** `REPORT_LANGUAGE=French`
- **Categories:** `CATEGORIES` in `trends_agent/config.py` (e.g. `beauty`, `childrens_fashion`, `home_decor`)
- **Tone and focus of the briefing:** the `SYSTEM` prompt in `trends_agent/analyst.py`

## Layout

```
trends_agent/
  pinterest.py         Pinterest Trends API client (token refresh, retries)
  metrics.py           rising / falling / monthly / quarterly / seasonal signals
  analyst.py           Claude prompt + structured report schema
  slack.py             Slack Block Kit formatting
  history.py           weekly snapshots in data/history/
  sample.py            synthetic data for offline testing
  get_refresh_token.py one-time Pinterest OAuth helper
  main.py              entry point
```

## Notes

- Pinterest publishes only *top* lists, so "falling" means negative growth inside those lists,
  plus keywords that dropped out since last week.
- Growth values of `10001` mean ">10000%", i.e. a breakout from a near-zero base.
- Respect the Pinterest Developer Terms when storing or sharing trend data.

MIT licensed. See `LICENSE`.
