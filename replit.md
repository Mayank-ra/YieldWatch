# DeFi Trigger Bot - Governance Dashboard & API Hub

## Overview

A full-stack web application serving as a central dashboard and API backend for a DeFi Trigger Bot system. The application ingests real-time DeFi analytics alerts (liquidation risks, yield arbitrage opportunities, health checks) and enables community-driven governance through a voting mechanism. External systems (AI engines, Telegram bots) integrate via webhooks to push alerts and votes, while the frontend provides live visualization of active triggers and voting states.

The system combines a FastAPI Python backend with a React/Vite frontend, featuring a cyberpunk-inspired dark mode aesthetic optimized for DeFi monitoring and decision-making.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture

**Framework & Build System:**
- React 18 with TypeScript via Vite for fast development and optimized production builds
- Wouter for lightweight client-side routing (no React Router dependency)
- TanStack Query (React Query) for server state management with automatic polling (3-second intervals for live data)

**UI Component System:**
- Shadcn/UI component library (New York style variant) with Radix UI primitives
- Tailwind CSS v4 (via @tailwindcss/vite plugin) for styling with custom design tokens
- Lucide React for iconography
- Custom fonts: Rajdhani (headings), JetBrains Mono (code/metrics), Inter (body text)

**Design Philosophy:**
- Dark mode by default with cyberpunk/DeFi aesthetic
- Green/red color coding for opportunities vs. risks
- Fully responsive mobile-first design
- Real-time countdown timers and live voting visualizations
- Progress bars and animation for dynamic user feedback

**State Management:**
- React Query handles all server state with automatic refetching
- Local component state for UI interactions (voting state, form inputs)
- No global state management library required

**Routing Structure:**
- `/` - Live Feed (active triggers dashboard)
- `/history` - Execution Logs (past triggers and outcomes)
- `/api` - API Hub (documentation for webhook integrations)

### Backend Architecture

**Dual Backend Approach:**
- **Primary Backend:** FastAPI (Python) on port 8000 handling all business logic
- **Proxy Layer:** Express.js (Node/TypeScript) on port 5000 proxying API requests to FastAPI
- Rationale: Leverages Python's data science ecosystem while maintaining Node.js build tooling compatibility

**API Design:**
- RESTful endpoints with CORS enabled for cross-origin requests
- Webhook receivers for external integrations (AI engines, Telegram bots)
- GET endpoints for frontend data consumption

**Core Endpoints:**
- `POST /api/webhook/trigger` - Ingest new alerts from AI Engine
- `POST /api/webhook/vote` - Accept votes from external systems (Telegram, web)
- `GET /api/triggers` - Fetch all triggers (active and historical)
- `GET /api/active-triggers` - Fetch only active triggers for live monitoring
- `POST /api/telegram/register` - Register Telegram user for notifications (telegram_user_id, telegram_chat_id, telegram_username)

**Data Models (FastAPI/SQLAlchemy):**
- **Triggers:** id, type (RISK/OPPORTUNITY/HEALTH), title, description, status (ACTIVE/EXECUTED/EXPIRED), created_at, expires_at, actions_json, pool_id (for DeFi pool deduplication)
- **Actions:** Embedded as JSON within triggers (id, description, type)
- **Votes:** TriggerID, UserID, Choice (ActionID), Weight (default: 1)
- **Users:** id, telegram_user_id, telegram_chat_id, telegram_username, created_at (for Telegram notifications)

**Business Logic:**
- Automatic expiration handling based on `expires_at` timestamp
- Vote aggregation and percentage calculation
- JSON serialization for flexible action structures
- **DeFi Llama Analytics Engine:** Background scanner fetches yields from DeFi Llama API every 60 minutes, filters pools with APY > 10% and TVL > $1M, creates triggers automatically with database-based deduplication via pool_id
- **Telegram Notifications:** Sends formatted messages to registered users when new high-yield opportunities are detected (requires TELEGRAM_BOT_TOKEN in Replit Secrets)

### Data Storage

**Database:**
- SQLite for development/MVP (file-based: `defi_triggers.db`)
- Drizzle ORM configured for PostgreSQL migration path
- Schema defined in `shared/schema.ts` (TypeScript) but currently unused—Python backend uses SQLAlchemy models

**Migration Strategy:**
- Current: SQLAlchemy auto-creates tables on startup
- Planned: Drizzle migrations via `drizzle-kit push` when switching to PostgreSQL
- Database provisioning expected via `DATABASE_URL` environment variable

**Data Patterns:**
- Soft deletes via status transitions (ACTIVE → EXECUTED/EXPIRED)
- Cascade deletes for votes when triggers are removed
- Time-series queries for historical analysis

### External Dependencies

**Third-Party Services:**
- **Neon Database (@neondatabase/serverless):** Serverless PostgreSQL driver for production deployment
- **Replit Infrastructure:** Dev banners, error overlays, cartographer plugin for Replit-hosted development

**Key NPM Packages:**
- `@tanstack/react-query` - Server state management and caching
- `date-fns` - Date formatting and manipulation (countdown timers)
- `drizzle-orm` + `drizzle-zod` - PostgreSQL ORM and schema validation
- `zod` - Runtime type validation
- `wouter` - Lightweight routing
- `vaul` - Drawer/modal primitives
- `cmdk` - Command palette component

**Python Dependencies (FastAPI Backend):**
- `fastapi` - Web framework
- `sqlalchemy` - ORM and database toolkit
- `pydantic` - Request/response validation
- `uvicorn` - ASGI server
- `aiohttp` - Async HTTP client for DeFi Llama API
- `python-telegram-bot` - Telegram Bot API integration

**Build & Development Tools:**
- Vite with React and TypeScript plugins
- ESBuild for server bundling
- Concurrently for running multiple dev processes
- PostCSS with Tailwind and Autoprefixer

**Integration Points:**
- **DeFi Llama Analytics Engine** (`server/analytics.py`): Automated background scanner fetches yields every 60 minutes, creates triggers for high-yield opportunities (APY > 10%, TVL > $1M), processes up to 10 pools per scan
- **Telegram Notification Service** (`server/telegram_service.py`): Sends formatted alerts to registered users with inline voting keyboards, gracefully handles missing bot token
- External AI Engine can push custom alerts via webhook
- Telegram Bot accepts user votes via webhook
- Frontend polls `/api/triggers` every 3 seconds for live updates
- Support for manual web-based voting simulation

**Environment Configuration:**
- `DATABASE_URL` - PostgreSQL connection string (required for production)
- `TELEGRAM_BOT_TOKEN` - Telegram Bot API token (optional - add via Replit Secrets to enable notifications)
- `NODE_ENV` - Development/production mode switching
- Vite dev server on port 5000, FastAPI on port 8000

**Recent Changes (Nov 22, 2025):**
- ✅ Integrated DeFi Llama Analytics Engine with hourly background scanning
- ✅ Added Telegram Bot with /start, /triggers, /help commands and inline voting keyboards
- ✅ Fixed critical Telegram voting bug (now uses query.answer to preserve inline keyboard for all voters)
- ✅ Implemented database-based pool deduplication using pool_id column
- ✅ Added User table to support Telegram user registration
- ✅ **Critical Express Proxy Fix**: Resolved 422 validation errors by using rawBody directly instead of double-encoding JSON through req.body when forwarding requests to FastAPI backend
- ✅ **Crossmint Wallet Integration - COMPLETE**:
  - Replaced hardcoded shared wallet with individual user wallets via Crossmint SDK
  - **Auth Context** (`client/src/lib/auth-context.tsx`): Integrated CrossmintProvider, CrossmintAuthProvider, CrossmintWalletProvider
  - **Login Page** (`client/src/pages/login.tsx`): Connect Wallet button triggers Crossmint authentication modal
  - **Authentication Methods**: Email OTP, Google, Twitter, Farcaster
  - **Wallet Creation**: Automatic Arbitrum smart wallet creation on first login with email signer
  - **Environment Configuration**: VITE_CROSSMINT_CLIENT_API_KEY loaded from `client/.env` (gitignored), example file at `client/.env.example`
  - **Security**: API keys excluded from repository via .gitignore, loaded from Replit Secrets
  - **User Experience**: Each user gets their own non-custodial wallet with email-based recovery
- ✅ **Voting System Enhancements**:
  - Voting window set to 5 minutes (allows sufficient time for community participation)
  - Early execution: Actions execute immediately when all registered voters have voted (no unnecessary waiting)
  - Timeout fallback: If not all votes are in, voting closes after 5 minutes and executes with available votes
- ✅ **Dynamic Trigger Management System - COMPLETE**:
  - New TriggerRules table with rule configuration (name, type, parameters, vote_options, is_active)
  - CRUD API endpoints: GET/POST /api/rules, DELETE /api/rules/{id}
  - ManageTriggers page at /manage with comprehensive rule builder form
  - **5 Fully Functional Trigger Types**:
    1. **YIELD**: Fetches from /yields/pools, filters stablecoin=True + apy>12 + tvl>1M, creates OPPORTUNITY triggers with Deposit action
    2. **RISK_TVL**: Fetches from /protocol/{slug}, triggers if change_1d < -15%, creates RISK triggers with Withdraw action
    3. **LIQUIDATION**: Calculates utilization from totalBorrowUsd/tvl, triggers if > threshold (based on health_factor), creates HEALTH triggers with Repay action
    4. **PEG**: Fetches from coins.llama.fi prices, triggers if stablecoin < $0.98, creates RISK triggers with Swap action
    5. **HACK**: Fetches from /hacks, filters by protocol_slugs, triggers on new incidents, creates RISK triggers with Revoke action
  - Rule-specific deduplication (pool_id includes rule ID) allows multiple rules for same asset
  - All executors respect rule parameters and vote_options
  - Pydantic validation for all 5 rule types (YieldRuleParameters, RiskTVLRuleParameters, LiquidationRuleParameters, PegRuleParameters, HackRuleParameters)
  - Analytics engine dispatcher calls all 5 executors sequentially every 60 minutes
- ✅ **Autonomous Execution Loop & Web3 Wallet Integration - COMPLETE**:
  - **Updated TriggerStatusEnum**: PENDING, VOTING, EXECUTING, COMPLETED, FAILED, EXPIRED (removed ACTIVE)
  - **TriggerDB Schema**: Added poll_message_id, winning_action, execution_tx_hash fields
  - **WalletService** (`server/wallet.py`): Web3.py integration with Arbitrum mainnet, supports simulation mode (no private key) or real execution (PRIVATE_KEY env var), implements transfer/swap/deposit/withdraw/repay/revoke actions
  - **TriggerScheduler** (`server/scheduler.py`): APScheduler running 60-second loop with 3 phases:
    - **Phase A (Detection)**: PENDING → VOTING (sends Telegram voting poll with 5-sec expiry for testing)
    - **Phase B (Resolution)**: VOTING → EXECUTING (tallies votes, determines winning action)
    - **Phase C (Execution)**: EXECUTING → COMPLETED/FAILED (calls WalletService, stores tx hash, sends Telegram confirmation)
  - **Lifecycle Flow**: Analytics creates PENDING → Scheduler opens VOTING → Community votes → Scheduler executes winner → On-chain transaction → COMPLETED with tx hash
  - **API Updates**: /api/webhook/trigger creates PENDING triggers, /api/webhook/vote allows voting on PENDING/VOTING status
  - **Deduplication**: Analytics checks for PENDING/VOTING/EXECUTING status to prevent duplicates while allowing re-creation after completion
  - **Environment Variables**: PRIVATE_KEY (optional - enables real on-chain execution), RPC_URL (defaults to Arbitrum mainnet), VITE_CROSSMINT_CLIENT_API_KEY (required for wallet authentication)
- ✅ **UI/UX Loading States & Immediate Scan Improvements - COMPLETE**:
  - **Dashboard (Live Feed)** (`client/src/pages/dashboard.tsx`):
    - Added skeleton loader cards (3 cards) with pulsing animation during initial load
    - Empty state UI when no active triggers exist with helpful message and scanning indicator
    - Background refetch indicator in "Real-time" badge (Loader2 spinning icon + "Syncing..." text when isFetching)
    - Dynamic active trigger count in subtitle
    - Improved error state with AlertCircle icon and clear messaging
  - **Manage Triggers Page** (`client/src/pages/manage-triggers.tsx`):
    - Submit button shows Loader2 spinning icon with "Scanning DeFi protocols..." text during rule creation
    - Enhanced toast notification mentions immediate scan: "Analytics engine is scanning for opportunities now. Check the Live Feed for new triggers."
    - Invalidates both 'rules' and 'triggers' query keys to refresh Live Feed immediately after rule creation
    - Improved loading state for rules list with Loader2 icon and "Loading trigger rules..." message
  - **Type System Updates** (`client/src/lib/mock-data.ts`):
    - Updated TriggerStatus type to match backend enums: PENDING, VOTING, EXECUTING, COMPLETED, FAILED, EXPIRED (was: ACTIVE, EXECUTED, EXPIRED)
  - **Immediate Scan Verification**:
    - Confirmed immediate targeted scan executes within 2 seconds of rule creation
    - Triggers appear in Live Feed automatically via 3-second polling
    - Background scanner continues running every 60 minutes for all active rules
  - **Concurrency Fix** (`server/analytics.py`):
    - scan_single_rule now waits for lock instead of skipping when background scan is running
    - Ensures immediate scans always execute, even during ongoing background scans
    - Proper state restoration in nested try/finally blocks prevents shared state corruption