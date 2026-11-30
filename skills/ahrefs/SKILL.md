---
name: ahrefs
description: "Use when pulling Ahrefs data by API or MCP. Count units."
license: MIT
compatibility: An Ahrefs API key in AHREFS_API_KEY (API-eligible plan); Python 3 (standard library); web access.
metadata:
  author: Justin Brock (jbrck)
  version: 0.2.1
  tags: seo, ahrefs, backlinks, keywords, competitors, brand-radar, api, mcp
  related_skills: query-research, content-opportunities, search-program, ai-answer-audit
---

# Ahrefs

**In plain terms:** Pulls data from Ahrefs, a paid service that estimates which websites link to yours and what people search for, and keeps track of how much each request costs.

Pulls Ahrefs data (organic keywords, top pages, backlinks, keyword metrics, SERPs, Brand Radar AI mentions) and logs what each request cost. Ahrefs numbers are Ahrefs' own estimates. Domain Rating, URL Rating, traffic, and keyword difficulty are vendor metrics, not Google data. Use them for direction and competitor context; when they disagree with Search Console or server logs, first-party data wins.

## When to Use
- Competitor keyword and content gaps, keyword volume and difficulty, who ranks for a query
- Referring domains, lost and broken backlinks for link reclamation
- Brand Radar share of voice and citations across AI assistants

Don't use for: your own clicks, impressions, or indexing (`search-console`), crawling (`technical-audit`, `screaming-frog`), your own sampled AI answers (`ai-answer-audit`).

## Prerequisites
- API v3 needs an eligible paid plan; other paid plans get only the free test queries. Workspace owners and admins create keys in Account settings, API keys [S:ahrefs-api-intro]. The user puts the key in `AHREFS_API_KEY`; never write it to a file or a message.
- MCP: Ahrefs hosts a Streamable HTTP server at `https://api.ahrefs.com/mcp/mcp` for Lite plans and up. Connecting runs an OAuth consent and creates an MCP-scoped key with a default limit of 200,000 units a month; MCP calls spend the same units as the API [S:ahrefs-mcp]. Connect it only with the user's approval, and have the agent ask before every tool call that writes or spends, because the API also manages Rank Tracker projects and Keywords Explorer lists [S:ahrefs-api-intro].

## Units (read before every pull)
- Cost per request is `max(50, per-row cost x rows)`. Per-row cost is the sum of every unique field in `select`, `where`, and `order_by`; most fields cost 1 unit, some 5 or 10. Cached responses cost nothing [S:ahrefs-api-limits].
- Units are non-refundable, and on pay-as-you-go plans extra units are charged automatically once the allowance runs out [S:ahrefs-api-intro].
- Free test queries: Site Explorer with `target` set to ahrefs.com, yep.com, or firehose.com, and Keywords Explorer or SERP Overview with only the keyword ahrefs, yep, or firehose. They return at most 100 rows [S:ahrefs-api-free-tests].
- Default rate limit is 60 requests a minute; HTTP 429 means slow down [S:ahrefs-api-intro].

## How to Run
Set `S` to this skill's `scripts` folder and run these from the engagement folder in a shell.

| Command | Does |
|---|---|
| `python3 $S/ahrefs_api.py get site-explorer/top-pages -p target=competitor.com -p date=2026-11-01 -p select=url,sum_traffic -p limit=50 --dry-run` | Prints the URL, sends nothing |
| `python3 $S/ahrefs_api.py get site-explorer/top-pages -p target=ahrefs.com -p date=2026-11-01 -p select=url,sum_traffic -p limit=50 --free-only` | Same shape on a free target, to read the per-row cost |
| `python3 $S/ahrefs_api.py estimate --cost-row 3 --rows 1000` | Units the real pull will cost |
| `python3 $S/ahrefs_api.py get site-explorer/organic-keywords -p target=competitor.com -p date=2026-11-01 -p country=us -p select=keyword,best_position,volume -p limit=500 > seo/ahrefs/organic-keywords-competitor.json` | Real pull; units saved in `meta.units` |
| `python3 $S/ahrefs_api.py limits` | Plan limits and usage |

## Procedure
1. **Estimate.** Run the request on a free target with `--free-only`, read `meta.units.cost_row`, then run `estimate` with the real row count. Done when the estimate is in the engagement notes. If it is over the budget the user set, ask before pulling.
2. **Shape.** Select only the fields you will use, set `limit`, and filter with a `where` JSON expression [S:ahrefs-api-filter-syntax]. Field names and required parameters are in the OpenAPI spec linked from the API docs; the API button in Ahrefs reports also produces a working cURL request [S:ahrefs-api-intro]. Do not guess field names.
3. **Pull.** Save to `seo/ahrefs/<endpoint>-<target>-<date>.json`. Each file keeps `meta` with parameters, fetch time, and units.
4. **Use.** Endpoint groups and where their data goes:
   - `site-explorer/organic-keywords`, `site-explorer/top-pages`, `competitive-analysis/content-gap`: `query-research` and `content-opportunities`
   - `site-explorer/refdomains`, `site-explorer/broken-backlinks`: the earned mentions work in `search-program`
   - `keywords-explorer/overview`, `keywords-explorer/matching-terms`: `query-research`
   - `serp-overview/serp-overview`: `page-review`, to see who ranks
   - `brand-radar/*`: `ai-answer-audit`, reported as a separate third-party panel, never merged with your own samples
5. **Report.** Label every number "Ahrefs estimate" with its date and country.

## Pitfalls
- Many Site Explorer endpoints require `date` and `target`, and list endpoints also require `select` (checked in the spec on 2026-11-28). `country` changes volume and traffic.
- Manually created keys have no per-key unit limit by default; put limits on keys while testing [S:ahrefs-api-intro] [S:ahrefs-mcp].
- Some endpoint groups need add-ons; for example, the Traffic Analytics endpoints need an Enterprise add-on [S:ahrefs-api-changelog].
- Domain Rating is not a Google metric. Never present it as one.

## Verification
- `cd $S && pytest -q` passes.
- Free smoke check with a key: `python3 $S/ahrefs_api.py get site-explorer/domain-rating -p target=firehose.com -p date=<today> --free-only` exits 0 with `"status": 200`.
- Read the changelog on every source review [S:ahrefs-api-changelog].

## Sources
- [S:ahrefs-api-intro] [S:ahrefs-api-limits] [S:ahrefs-api-free-tests] [S:ahrefs-api-filter-syntax] [S:ahrefs-api-changelog] [S:ahrefs-mcp]
