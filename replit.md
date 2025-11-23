# DeFi Trigger Bot - Governance Dashboard & API Hub

## Overview

This project is a full-stack web application that serves as a central dashboard and API backend for a DeFi Trigger Bot system. It ingests real-time DeFi analytics alerts (liquidation risks, yield arbitrage opportunities, health checks) and facilitates community-driven governance through a voting mechanism. External systems like AI engines and Telegram bots integrate via webhooks for alerts and votes. The frontend provides live visualizations of active triggers and voting states, all presented with a cyberpunk-inspired dark mode aesthetic optimized for DeFi monitoring and decision-making. The system combines a FastAPI Python backend with a React/Vite frontend.

The project's ambition is to empower DeFi users with real-time insights and a transparent governance mechanism to act on crucial market events, fostering a more secure and profitable decentralized finance ecosystem.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend

The frontend is built with React 18 and TypeScript using Vite, featuring a responsive, mobile-first design with a cyberpunk/DeFi dark mode aesthetic. It utilizes Shadcn/UI with Radix UI primitives and Tailwind CSS for styling. Server state management is handled by TanStack Query with 3-second polling for live data, while Wouter manages client-side routing. Key features include real-time countdown timers, live voting visualizations, and dynamic user feedback through progress bars and animations.

### Backend

The backend employs a dual architecture: a primary FastAPI (Python) application handles all business logic on port 8000, and an Express.js (Node/TypeScript) proxy on port 5000 forwards API requests to FastAPI. This setup leverages Python's data science capabilities while maintaining Node.js compatibility. The API is RESTful with CORS enabled, providing webhook receivers for external integrations and GET endpoints for frontend data consumption.

**Core Functionality:**
- **Trigger Management:** Ingests and manages various trigger types (YIELD, RISK_TVL, LIQUIDATION, PEG, HACK) based on configurable rules. Triggers have a lifecycle (PENDING, VOTING, EXECUTING, COMPLETED, FAILED, EXPIRED).
- **Vote Aggregation:** Supports community voting on triggers, determining winning actions based on aggregated votes.
- **DeFi Analytics Engine:** Integrates with Pyth Network for real-time US Treasury rates and DefiLlama for over 18,000 DeFi yield pools, performing intelligent filtering based on risk premium over risk-free rates.
- **Telegram Notifications:** Sends formatted alerts and interactive voting polls to registered users, including detailed risk context.
- **Autonomous Execution Loop:** A scheduler manages the trigger lifecycle, from detection to vote resolution and on-chain execution.
- **Web3 Wallet Integration:** Uses `web3.py` for interacting with Arbitrum mainnet, supporting various DeFi actions (transfer, swap, deposit, withdraw, repay, revoke) with an optional real execution mode via `PRIVATE_KEY`.
- **User Authentication:** Integrated Crossmint SDK for user authentication and automatic non-custodial Arbitrum smart wallet creation on first login, with email-based recovery.

**Data Models:**
- **Triggers:** Records alerts with type, title, description, status, and associated actions.
- **Actions:** Embedded JSON within triggers detailing executable steps.
- **Votes:** Records user votes for specific trigger actions with a weight.
- **Users:** Stores Telegram user information for notifications.
- **TriggerRules:** Configurable rules defining how triggers are created and their parameters.

### Data Storage

The project uses SQLite for development (`defi_triggers.db`) with a planned migration path to PostgreSQL, configured via Drizzle ORM. SQLAlchemy models are currently used by the Python backend for database interactions. Data patterns include soft deletes via status transitions and time-series queries for historical analysis.

## External Dependencies

### Third-Party Services

- **Neon Database:** Serverless PostgreSQL database for production deployments.
- **Pyth Network:** Provides real-time on-chain price feeds for US Treasury interest rates.
- **DefiLlama:** Comprehensive DeFi data aggregator for yield pools, TVL, and protocol information.
- **Crossmint:** SDK for user authentication and non-custodial smart wallet creation.
- **Telegram Bot API:** For sending notifications and receiving votes.

### Key Libraries and Frameworks

- **Frontend:** React, Vite, Wouter, TanStack Query, Shadcn/UI, Radix UI, Tailwind CSS, Lucide React, date-fns, zod, vaul, cmdk.
- **Backend:** FastAPI, SQLAlchemy, Pydantic, Uvicorn, Aiohttp, Python-Telegram-Bot, Web3.py, APScheduler.

### Integration Points

- **DeFi Llama Analytics Engine:** Hourly background scanner for high-yield opportunities.
- **Telegram Notification Service:** Sends formatted alerts and handles inline voting.
- **External AI Engine:** Can push custom alerts via a dedicated webhook.
- **Frontend:** Polls backend for live trigger updates.
- **Crossmint SDK:** Handles user wallet authentication and creation.