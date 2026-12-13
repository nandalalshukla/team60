# Sahay

Sahay gives students a place to talk through what’s weighing on them and find a next step. Choose a guide for **health, mental wellbeing, finance, academics, or accommodation** on the web or in Telegram.

[Open the web app](https://sahay-team60-94c49d.malaysiawest.cloudapp.azure.com) · [Chat on Telegram](https://t.me/sahayteam60bot)

## Architecture

![Sahay architecture showing the web and Telegram channels, Azure Docker deployment, safety-first counselling pipeline, Neon Postgres, and Gemini quota failover](docs/architecture.svg)

![Icon-based Sahay architecture with separate request–response cycles for the web and Telegram](docs/request-response.svg)

Both channels share the FastAPI counselling engine. It checks for urgent safety needs first, keeps a conversation with each guide, and grounds campus answers in stored records. When Gemini hits quota, the backend can retry with another key while keeping the conversation context.

## Run locally

1. Start the FastAPI service with Python 3.12+, `uv`, a development Postgres database with pgvector, and a Gemini key. Follow the [backend setup](backend/README.md).
2. In `frontend`, set `NEXT_PUBLIC_SUPPORT_API_URL=http://localhost:8000` in `.env.local`, then run `npm ci` and `npm run dev`. Open [localhost:3000](http://localhost:3000).

The diagram shows the deployed Azure version. The Telegram and Azure Compose updates are ahead of the checked-in source. Verify campus contacts and escalation routes before inviting students to rely on the directory.
