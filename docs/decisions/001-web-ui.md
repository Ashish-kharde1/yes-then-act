# 001: Web UI with React and Vite

Date: 27 December 2026

**Problem:** the demo needs one work screen with a ticket list, the agent's steps, and Approve and Reject buttons.

**Options**

| Option | For | Against |
|---|---|---|
| Gradio | Fastest to build | Looks like a model demo, and a custom ticket screen is hard to shape |
| Next.js | Server rendering, routing, API routes | Needs its own Node server, and FastAPI already does the server work |
| React + TypeScript + Vite | Builds to plain static files | No server rendering, which this screen does not need |

**Choice:** React + TypeScript + Vite, in `web/`.

**Reason:** it is one screen with no login and no need for search ranking. FastAPI can serve the built files, so one Docker image runs everything.

**Change this if:** the project grows into many public pages that search engines must read.
