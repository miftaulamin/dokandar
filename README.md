# Dokandar — E-commerce SaaS

One-click storefront SaaS for non-technical ecommerce owners (Bangladesh-first, COD).

Monorepo. Each app deploys independently; shared code lives in `packages/`.

## Apps

| App | Owner | What |
|---|---|---|
| `apps/storefront` | Anik | Customer-facing shop — **3 template themes** (Makeup, Gadget, Groceries). One codebase, theme switched by config. The live shop a merchant's customers see. |
| `apps/merchant-dashboard` | Miftaul | Shop-owner admin panel (HTML/CSS/JS prototype, porting to the real stack next). |
| `apps/platform-admin` | — (TBD) | Internal SaaS operator panel: stores, subscriptions, support, system health. You-only. |
| `apps/marketing` | Anik | Public marketing site: pricing, features, blog. |
| `apps/mobile` | Sajid | Merchant panel mobile app (Capacitor shell of the dashboard). |
| `apps/payments` | Sajid | Payment integration service: per-store gateway adapters (SSLCommerz etc., merchant's own keys), webhooks, reconciliation. |

## Packages (shared)

| Package | What |
|---|---|
| `packages/ui` | Shared UI (buttons, cards, sidebar) — one source of truth |
| `packages/types` | Shared types: Product, Variant, Order, Store, ThemeConfig… |
| `packages/config` | Brand: color `#3B1EFF`, fonts (Bricolage Grotesque headings / Plus Jakarta Sans body) |

## Rules
- Work on branches: `feat/<app>-<thing>`, PR into `main`
- One app per folder under `apps/` — cross-app changes go through `packages/`
- Storefront themes differ by config/tokens, never by forked code
