# Putting the public guest version online

Visitors need only a browser. No sign-up: each gets their own temporary records, deleted after 24 hours
without use. The KP rules decide verdicts and dates as always; a cloud AI reads typed questions and words
the answers. Without `KP_PUBLIC_HOST` the app behaves as before (this computer only, LM Studio).

## Steps

1. Create an API key at [console.groq.com](https://console.groq.com) (the default provider).
2. On a host that builds a `Dockerfile` and gives you an HTTPS address (Render, Railway, Fly.io, or your own
   server behind a reverse proxy), connect this repository.
3. Set these environment variables in the host's dashboard. Never put the key in the repository.

   | variable | value |
   |---|---|
   | `KP_PUBLIC_HOST` | your address without `https://`, e.g. `kp.example.com` |
   | `KP_LLM_KEY` | your API key |

4. Open the address, add a person, and ask one question on the Ask tab.

## Optional settings

| variable | default | meaning |
|---|---|---|
| `KP_LLM_URL` | `https://api.groq.com/openai/v1` | any OpenAI-compatible HTTPS address |
| `KP_LLM_MODEL` | `openai/gpt-oss-20b` | |
| `KP_LLM_REASONING` | `low` | set empty if the provider rejects `reasoning_effort` |
| `KP_AI_PER_IP` | `20` | typed questions per visitor per day |
| `KP_AI_TOTAL` | `90` | AI calls per day for the whole site (a question uses about 2); raise it on a paid plan |
| `KP_GUEST_HOURS` | `24` | how long unused records are kept |
| `KP_MAX_GUESTS` | `500` | most visitor sessions held at once |
| `KP_GUEST_DIR` | system temp folder | where visitor records are written |

## Limits to know

* Run **one** server process. The limits are counted in memory and reset on restart.
* The app trusts the last `X-Forwarded-For` entry as the visitor's address, so keep it behind your host's
  proxy rather than exposing the port directly.
* PDF reports are made with the visitor's own Print dialog ("Save as PDF").
* You are handling strangers' birth details. Say who runs the site and check the privacy law where your
  visitors live.
* The licence is AGPL: the site links to the source code. If you change the code, publish your version and
  update that link in `app/static/js/app.js`.
