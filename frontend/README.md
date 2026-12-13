# Sahay frontend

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

The API must allow the frontend origin through CORS. The frontend creates a session on the first message and sends subsequent messages to `/api/chat`. Set the environment variable before building for deployment.

With the API connected, the composer accepts PDFs, UTF-8 text files, and JPEG, PNG, or WebP images. The microphone fills the editable draft through browser speech recognition. Assistant replies can be read aloud using browser speech synthesis.
