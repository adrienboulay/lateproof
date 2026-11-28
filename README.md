# LateProof

**Your train is late. LateProof tells you what to do, tells you what you are owed, and proves the delay to your boss in 3 seconds, sealed on Solana.**

| | |
|---|---|
| **Demo video (2 min)** | https://youtu.be/bprK2UhxoTc |
| **Live app** | https://adrienboulay.github.io/lateproof/ |
| **30-second demo, no train needed** | https://adrienboulay.github.io/lateproof/app.html#/demo loads a real late train from yesterday, already sealed on Solana. It walks through the official delay, the compensation, a signed certificate, its verification and the monthly story. |
| **Solana program (devnet)** | `8RKxwUR3X1vUG2HD2ruHYaPFa9ahExbMsCzg1L44aJeu` ([explorer](https://explorer.solana.com/address/8RKxwUR3X1vUG2HD2ruHYaPFa9ahExbMsCzg1L44aJeu?cluster=devnet)) |
| **Config account** | `8i5uNfUeytmbgExRg5Kw621L15MMRqEPuuhXkwYHQqCJ` · oracle `2f97V5ZQoatB2Yrowkh7ZLYh93cXxzf2mkr8m9Rab1P1` |
| **Paid API for AI agents (x402)** | https://adrienboulay.github.io/lateproof/api.html |
| **Press ranking of the least punctual lines** | https://adrienboulay.github.io/lateproof/classement.html |
| **Team** | Solo, from Paris. Dev3pack Global Hackathon, 27–29 November 2026 |

## Hackathon requirements
| Requirement | Where |
|---|---|
| Our own Solana program in Rust, deployed at least to devnet | [`program/`](program/), Anchor 1.1, deployed and initialized on devnet on 27 November 2026 |
| Program address in the README | Table above |
| Public repository, README and setup instructions | This repository, [Run it yourself](#run-it-yourself) |
| Open source | [MIT License](LICENSE) |
| Demo video under 3 minutes | [youtu.be/bprK2UhxoTc](https://youtu.be/bprK2UhxoTc) (2:04) |
| Live demo link | [Live app](https://adrienboulay.github.io/lateproof/) and [judge demo](https://adrienboulay.github.io/lateproof/app.html#/demo) |
| Built before vs. during the hackathon | [Built before / during the hackathon](#built-before--during-the-hackathon) |
| Solana libraries and SDKs | Anchor + LiteSVM (Rust), `solders` (Python publisher), `@solana/kit` + `@x402/svm` (agent), raw Solana JSON-RPC in the browser. Details in [How Solana is used](#how-solana-is-used) |
| x402 bonus | [x402: an API that AI agents pay per call](#x402-an-api-that-ai-agents-pay-per-call) |
| ElevenLabs track: which integration path | [ElevenLabs integration](#elevenlabs-integration) |

## The problem
French trains are often late: about one TGV in seven arrives more than 15 minutes late. Each time, commuters and business travellers face three questions at once:
- **What do I take instead?** The next train, another line, or a metro?
- **What am I owed?** Every operator and every region has its own compensation rules. Most people never claim.
- **How do I prove it?** The official delay slip arrives the next day and does not prove *you* were on the train. A screenshot is easy to fake.

## What it does
1. **Before the trip.** A live map of every SNCF train in France (TGV, OUIGO, Intercités, TER) and, in Île-de-France, RER, Transilien, metro and tram, refreshed every 2 minutes. Strikes and planned works are flagged on your route. The journey planner finds direct trips and trips with one change, uses known delays to check that the connection still works, and adds planned timetables for trains not yet in the live feed. Your favourite trip is checked every morning, and one tap starts guidance on the best option.
2. **During the trip.** One tap on « Je suis à bord »: LateProof finds your train and follows its delay stop by stop. Your location never leaves the phone.
   - **Gus**, a small robot conductor, answers by text or voice, from our live data with built-in rules: line status, next departures, a train by number, strikes, your usual trip, passenger rights. No AI account is needed and he never invents times. An LLM on the server (Gemini, through tools on the same data) handles any other phrasing.
3. **After the trip.**
   - **Compensation:** the official scale for your operator or region (TGV INOUI / Intercités G30, OUIGO, TER rules per region), an estimate, a prefilled claim with every field ready to copy, and a reminder before the deadline. LateProof never sends a claim on your behalf.
   - **Delay certificate:** signed by your phone (a passkey when available, otherwise a browser key) and shared as a link or a ready-made e-mail. You choose which fields to reveal: hidden fields stay sealed, so the certificate stays verifiable.
   - **Verification:** your manager opens the link, with no account and no app. The page checks the signature, the selective disclosure, and the delay against the official records. It then reads the day's fingerprint **directly on Solana** and recomputes it in the browser from the public list of records.
4. **Share and anticipate.**
   - A monthly summary as a 1080×1920 story image, read aloud by an **ElevenLabs** voice.
   - A public ranking of the least punctual lines, metro and tram included, for the press (CSV export, method, source to quote).
   - An **experimental** delay forecast per line.
   - All three rest on our own records, which started on 22 November 2026. The pages say so up front.

## How Solana is used
The program lives in [`program/`](program/), written in Rust with Anchor. It stores **fingerprints only**: no names, e-mails or locations.

| Instruction | What it does | Status |
|---|---|---|
| `initialize`, `set_oracle` | Config account with the admin and the oracle allowed to publish | Live on devnet |
| `post_delay_root` | Once a day, the oracle publishes the Merkle root of every train delay recorded that day. One immutable PDA per day | **Live, every night** (GitHub Actions, `delay-roots` workflow). First root: 26 November 2026, 61,867 records ([transaction](https://explorer.solana.com/tx/4iCgbnZeUKDvdzxvtCEVYKD14WeM9Rk5ayBuBHFCTf6ssV8UADbZ9seE8LZUspQaypNVxjsw4H2AdBKyw8txWQ6B?cluster=devnet)) |
| `post_cert_root` | Hourly root of the certificates created in that hour. The program rejects a root posted before the hour starts or more than 2 hours after it ends, so a certificate cannot be backdated, not even by us | In the program and tested. No job publishes it yet |
| `verify_delay`, `verify_certificate` | Check a record against a published root on-chain (sorted-pair SHA-256 Merkle proof, domain-separated leaves) | In the program and tested. Not yet called by the app |

**End to end today:**
1. The recorder logs every train's delay all day.
2. At night, [`recorder/delay_roots.py`](recorder/delay_roots.py) builds the Merkle tree. It signs and sends `post_delay_root` with **`solders`**, archives the full list of records, and checks that the Python and Rust trees give identical roots on shared test vectors.
3. A certificate embeds the canonical delay records it relies on.
4. [`site/verif.html`](site/verif.html) reads the day's root account with Solana JSON-RPC (`getAccountInfo`, devnet, finalized). It downloads the archived list, recomputes the root in the browser and checks that the certificate's records are in it. The page turns red if anything differs.

**Tests:** 7 LiteSVM tests (`cargo test`), covering roots, the certificate time window, proofs and access control.

## x402: an API that AI agents pay per call
Two paid HTTP APIs, served by Supabase Edge Functions ([`supabase/functions/advice`](supabase/functions/advice/), [`supabase/functions/reseau`](supabase/functions/reseau/), shared paywall in [`_shared/x402.ts`](supabase/functions/_shared/x402.ts)):
- **`advice`** (0.01 USDC): live trip advice from A to B, including delays, plan B and passenger rights.
- **`reseau`** (0.005 USDC): network status for a line, with delays, strikes and works over N days.

**How a call works:**
1. A call without payment gets **HTTP 402**, with x402 v2 `exact` requirements: USDC on Solana devnet, the amount and the receiving address.
2. The demo agent ([`x402/agent.mjs`](x402/agent.mjs), official `@x402/fetch`, `@x402/core`, `@x402/svm` and `@solana/kit`) signs the payment and retries.
3. The function verifies and settles the payment through the x402 facilitator, then answers.
4. Each settled payment is logged and shown on [the API page](https://adrienboulay.github.io/lateproof/api.html), with its Solana transaction.

No account and no API key: the payment is the authentication. Run it with the `x402` workflow.

## ElevenLabs integration
Integration path: the **ElevenLabs REST API, called from Supabase Edge Functions** (no SDK, no agent platform). The API key stays in the server secrets.

| Feature | Endpoint | Where |
|---|---|---|
| **Monthly voice summary** (« Mon mois » › « Écouter mon mois »): a short script written from the month's numbers is read aloud and can be downloaded as MP3 | **Text to Speech** `POST /v1/text-to-speech/{voice_id}`, model `eleven_flash_v2_5`, `mp3_44100_64` | [`supabase/functions/voice/index.ts`](supabase/functions/voice/index.ts) |
| **Voice questions to Gus** on browsers without built-in dictation (Firefox, Brave) | **Speech to Text** (Scribe) `POST /v1/speech-to-text`; the audio is transcribed, then discarded | [`supabase/functions/assistant/stt.ts`](supabase/functions/assistant/stt.ts) |

**Privacy:** the voice summary receives **only numbers** (trip count, minutes lost, amount owed), never stations or trains. The function rejects any other input.

**Limits and fallback:** a per-visitor and a global daily quota protect the free plan. If the API is unavailable, the page falls back to the browser's own speech synthesis.

## Other sponsor tools
- **Supabase:** Postgres for live and historical data, Storage for nightly archives, and Edge Functions for the copilot, voice, x402 APIs and admin. Public pages only call `SECURITY DEFINER` functions with the publishable key; row-level security is on for every table.
- **Firecrawl:** reads a public strike calendar twice a day and adds strikes to the map and to Gus's answers ([`recorder/strike_watch.py`](recorder/strike_watch.py)). Calls go through a shared cache with a daily credit cap.

## Architecture
```mermaid
flowchart LR
  subgraph Sources
    G[SNCF GTFS-RT + static GTFS]
    P[Île-de-France Mobilités PRIM]
    C[Strike calendar via Firecrawl]
  end
  subgraph GA[GitHub Actions]
    R[Recorder, every 2 min]
    N[Nightly: archive, Merkle root, timetables]
  end
  subgraph SB[Supabase]
    DB[(Postgres)]
    ST[(Storage: daily archives)]
    F[Edge Functions: Gus, voice, x402 APIs]
  end
  S[Solana devnet: LateProof program]
  W[Web app on GitHub Pages]
  E[ElevenLabs API]
  A[AI agent]
  G --> R
  P --> R
  C --> N
  R --> DB
  N --> DB
  N --> ST
  N -- post_delay_root --> S
  W -- public SQL functions --> DB
  W --> F
  F --> E
  A -- x402 USDC payment --> F
  W -- getAccountInfo --> S
  W -- archived records --> ST
```

## Repository layout
| Folder | What | Runs on |
|---|---|---|
| [`program/`](program/) | Solana program (Anchor), LiteSVM tests, initialize script | Solana devnet |
| [`recorder/`](recorder/) | Real-time recorder (SNCF GTFS-RT, IDFM PRIM), SQL schema and public functions, nightly archive, Merkle roots, Solana publisher, strike watch | GitHub Actions + Supabase Postgres |
| [`supabase/functions/`](supabase/functions/) | `assistant` (Gus: LLM with tools, speech to text), `voice` (ElevenLabs TTS), `advice` and `reseau` (x402), `admin` | Supabase Edge Functions (Deno) |
| [`site/`](site/) | Web app: home, live map and journey planner, Gus, my trips and certificates, verification page, ranking, API page | GitHub Pages |
| [`x402/`](x402/) | Demo agent that pays the APIs in USDC | Node.js (GitHub Actions) |
| `.github/workflows/` | Recorder, nightly jobs, deploys, tests, uptime checks | GitHub Actions |

## Run it yourself
Secrets live only in GitHub Actions secrets, never in the code.
- **Program:**
  - Open the repository in GitHub Codespaces. `.devcontainer/` installs Rust, the Solana CLI and Anchor.
  - Then run `cd program && anchor build && cargo test`.
  - To deploy your own copy: `anchor deploy --provider.cluster devnet`, then `python program/scripts/initialize.py`. See [`program/README.md`](program/README.md).
- **Database and recorder:**
  - Create a Supabase project and set `DATABASE_URL` (and `PRIM_API_KEY` for Île-de-France).
  - Run `python recorder/load_reference.py` (it applies the whole SQL schema and loads the timetables), then `python recorder/record_sncf_cloud.py`.
  - The workflows in `.github/workflows/` run these on a schedule. Details in [`recorder/README.md`](recorder/README.md).
- **Edge Functions:**
  - Run `supabase functions deploy assistant voice advice reseau --no-verify-jwt`.
  - Set the keys as function secrets: `GEMINI_API_KEY` and `ELEVENLABS_API_KEY` (optional), plus `X402_PAY_TO`.
  - Tests: `deno test --allow-env supabase/functions/`.
- **Site:**
  - Static files in `site/`, served by any static server (for example `python -m http.server -d site`).
  - Add a `site/config.js` with your Supabase URL and **publishable** key. The deploy workflow generates it.
- **x402 agent:** run `cd x402 && npm install && node agent.mjs`, with a devnet keypair that holds devnet USDC (see the `x402` workflow).

## Honest limits
- **Short history:** our records started on 22 November 2026. The ranking and the forecast say so and are labelled experimental.
- **Metro and RATP trams:** they publish no real-time timetable. Their delays are measured from planned headways against real passages, confirmed by announced disruptions.
- **Proof of presence:** a certificate proves the train's real delay and when the holder checked in. It does not prove the holder was physically on board; the verification page says exactly that.
- **Network:** everything on Solana runs on **devnet**.

## Built before / during the hackathon
The hackathon allows earlier code related to Solana. The split below matches the git history.
- **Before the kickoff (23–26 November 2026):**
  - the delay recorder and its database;
  - the first web app: map, journey planner, my trips, certificates, verification page;
  - a first version of the copilot;
  - the Solana program code and its tests (not deployed);
  - the development environment.
- **During the hackathon (27–28 November 2026):**
  - **Solana:** devnet deployment and initialization; the nightly on-chain delay root; the verification page reading the root on Solana and recomputing it in the browser.
  - **x402:** the two paid APIs, the demo agent and the API page.
  - **ElevenLabs:** the monthly voice summary (Text to Speech) and the Scribe dictation fallback.
  - **Gus:** built-in answers with no AI account; Gemini with tools; English version.
  - **Map:** live guidance « Lancer mon trajet », metro and tram journeys, planned timetables in the journey planner.
  - **Compensation:** rules per operator and per region, prefilled claims, deadline reminders.
  - **Judge demo and sharing:** the judge demo, monthly story, press ranking with metro and tram, experimental forecast, certificate e-mail.
  - **Product polish:** owner dashboard, site audit (legal pages, SEO, rate limits, uptime checks), new art direction, MIT licence.
  - **Repository:** the three repositories merged into this one.

## License
Code released under the [MIT License](LICENSE). The LateProof name, logo and the Gus mascot are not covered by the licence. Data comes from SNCF open data and Île-de-France Mobilités under their own open licences (Licence Mobilités / ODbL).
