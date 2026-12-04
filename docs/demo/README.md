# Client demo kit

Material for showing Scope to a small business owner. Everything uses the made-up demo company Cedar & Pine Home Services; nothing here is a real business or person.

| File | What it is |
|---|---|
| `scope-demo-walkthrough.mp4` | Silent walkthrough, 2 min 14 s, 1440 × 900, captions on screen, no sound. Overview, leads, clients, weekly review, how the AI works (agent loop and connections map), approvals, agents, live feed |
| `../images/how-ai-helps-1-agent-loop.png` | Slide: how one agent works, as a loop (wakes, reads, rules or AI, checks itself, drafts, you decide) |
| `../images/how-ai-helps-2-connects.png` | Slide: how Scope connects to the business: CRM and allowed MCP tools, read-only connectors, agents, Amazon Bedrock, approvals, guardrails |
| `../images/how-ai-helps-3-live-feed.png` | Slide: what the agents did today, what waits, time saved, changes made without approval (0), AI cost |

The slides are 2400 × 1350 PNGs saved from the **How AI helps** screen (`/:org/how-ai-helps`). Its "Save all (3 images)" button saves a fresh set for whichever company is selected.

## Recording the video again

The video is recorded from the local production build with Playwright (`apps/web/scripts/record-walkthrough.mjs`). It costs nothing and touches no AWS resource.

```bash
cd apps/web && pnpm build
```

```bash
cd apps/web && pnpm preview --port 4173
```

In a second terminal:

```bash
cd apps/web && node scripts/record-walkthrough.mjs /tmp/scope-video
```

```bash
ffmpeg -i /tmp/scope-video/<file printed above>.webm -c:v libx264 -crf 18 -preset slow -pix_fmt yuv420p -movflags +faststart -an docs/demo/scope-demo-walkthrough.mp4
```

The recording approves one item in Approvals; that is kept in the recording browser only.

## Retaking the README screenshots

With the same build running on port 4173 (`pnpm build && pnpm preview --port 4173` in `apps/web`):

```bash
cd apps/web && pnpm readme-shots
```

This writes `docs/images/demo-overview-mac.png` (1440 × 900 at 2x) and `docs/images/demo-overview-iphone.png` (393 × 852 at 3x), both of the Overview in light mode. Retake them after any change to the look of the app.
