# Uni Pal frontend

Install dependencies and run the Next.js development server from `frontend`.

```sh
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000). The default preview uses scripted replies in the current tab and has no campus contact data.

When the backend implements the API in the project SRS, set the following in `frontend/.env.local` and restart the dev server.

```dotenv
NEXT_PUBLIC_SUPPORT_API_URL=http://localhost:8000
```

The API must allow the frontend origin through CORS. The frontend creates a session on the first message, sends subsequent messages to `/api/chat`, and deletes the session on **Start over**. Set the environment variable before building for deployment.
