# 🎬 CineBook — Enterprise Movie Ticket Booking & Theater Management Platform

[![Live Demo](https://img.shields.io/badge/Netlify-Live%20Frontend-00C7B7?style=for-the-badge&logo=netlify)](https://rishiraj01.online/)
[![Backend API](https://img.shields.io/badge/Render-Spring%20Boot%20API-46E3B7?style=for-the-badge&logo=render)](https://cinebook-movie-booking-platform-rishi-raj.onrender.com)
[![Java 21](https://img.shields.io/badge/Java-21-orange.svg?style=for-the-badge&logo=openjdk)](https://www.oracle.com/java/)
[![Spring Boot](https://img.shields.io/badge/Spring%20Boot-3.3.5-brightgreen.svg?style=for-the-badge&logo=springboot)](https://spring.io/projects/spring-boot)
[![React 18](https://img.shields.io/badge/React-18-blue.svg?style=for-the-badge&logo=react)](https://react.dev/)
[![License](https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge)](LICENSE)
[![Quality Gate](https://img.shields.io/badge/CI%2FCD-Quality%20Gate%20Enforced-blue?style=for-the-badge&logo=githubactions)](https://github.com/RishiRaj0128/Cinebook-Movie-Booking-Platform_Rishi_Raj/actions)

> 🌐 **Live Web Application (Netlify / Custom Domain):** [https://rishiraj01.online/](https://rishiraj01.online/)  
> ⚙️ **Production REST API (Render):** [https://cinebook-movie-booking-platform-rishi-raj.onrender.com](https://cinebook-movie-booking-platform-rishi-raj.onrender.com)  
> 📚 **Swagger / OpenAPI Docs:** [https://cinebook-movie-booking-platform-rishi-raj.onrender.com/swagger-ui.html](https://cinebook-movie-booking-platform-rishi-raj.onrender.com/swagger-ui.html)

**CineBook** is a production-ready, full-stack movie ticket reservation and cinema management system engineered for high-concurrency ticket bookings, real-time seat locks, regional cinema discovery, embedded trailer streaming, and automated gate ticket pass validation.

Built with a **Spring Boot 3 (Java 21)** REST backend, **Neon Cloud PostgreSQL**, a **React 18 (TypeScript)** single-page application, and integrated with **Groq AI (`openai/gpt-oss-120b`)** for natural language movie recommendations.

---

## Table of Contents
1. [Executive Summary](#1-executive-summary)
2. [Key Capabilities & Features](#2-key-capabilities--features)
3. [System Architecture & Dual-Backend Tech Stack](#3-system-architecture--dual-backend-tech-stack)
4. [Deep-Dive Design Diagrams (Mermaid.js)](#4-deep-dive-design-diagrams-mermaidjs)
   - [4.1 Dual-Backend Architecture](#41-dual-backend-architecture)
   - [4.2 Entity-Relationship (ER) Schema](#42-entity-relationship-er-schema)
   - [4.3 Booking & Gate Verification Sequence](#43-booking--gate-verification-sequence)
   - [4.4 Seat Lock Lifecycle State Machine](#44-seat-lock-lifecycle-state-machine)
5. [Core Business Logic & Algorithms](#5-core-business-logic--algorithms)
   - [5.1 Real-Time Seat Hold & Concurrency Control](#51-real-time-seat-hold--concurrency-control)
   - [5.2 Dynamic Tiered Pricing Model](#52-dynamic-tiered-pricing-model)
   - [5.3 Universal QR Gate Pass Engine](#53-universal-qr-gate-pass-engine)
6. [Financial Transaction & Payment Engineering (Enterprise Deep Dive)](#6-financial-transaction--payment-engineering-enterprise-deep-dive)
   - [6.1 Functional Domain Modeling & Rule Engine](#61-functional-domain-modeling--rule-engine)
   - [6.2 Cryptographic Idempotency & Distributed Claim State Machine](#62-cryptographic-idempotency--distributed-claim-state-machine)
   - [6.3 Concurrency Control & Deadlock-Free Ordering](#63-concurrency-control--deadlock-free-ordering)
   - [6.4 Double-Entry Append-Only Ledger](#64-double-entry-append-only-ledger)
   - [6.5 Strict Finite State Machine](#65-strict-finite-state-machine)
   - [6.6 Smallest Integer Currency Discipline (Paise)](#66-smallest-integer-currency-discipline-paise)
   - [6.7 Saga Pattern & Distributed Compensation](#67-saga-pattern--distributed-compensation-4-step-end-to-end-orchestration)
   - [6.8 Webhook Ingestion & Replay Deduplication](#68-webhook-ingestion--replay-deduplication)
   - [6.9 Induced Failure Recovery & Post-Mortem Log](#69-induced-failure-recovery--post-mortem-log)
7. [Agentic AI Platform, Hybrid Retrieval & LLM Evaluation](#7-agentic-ai-platform-hybrid-retrieval--llm-evaluation)
   - [7.1 Dual-Backend Architecture & Strict Transactional Boundaries](#71-dual-backend-architecture--strict-transactional-boundaries)
   - [7.2 Two-Stage Hybrid Retrieval & Reciprocal Rank Fusion (RRF)](#72-two-stage-hybrid-retrieval--reciprocal-rank-fusion-rrf)
   - [7.3 Pydantic-Enforced Structured Tool Inputs & Outputs](#73-pydantic-enforced-structured-tool-inputs--outputs)
   - [7.4 Prompt Engineering & Defense-in-Depth](#74-prompt-engineering--defense-in-depth)
   - [7.5 Empirical Evaluation Metrics (Offline vs. Live)](#75-empirical-evaluation-metrics-offline-vs-live)
   - [7.6 Cross-Domain Application: Career Assistance & Job Discovery](#76-cross-domain-application-career-assistance--job-discovery-eg-elip)
8. [REST API Documentation](#8-rest-api-documentation)
9. [Security & Authentication Model](#9-security--authentication-model)
10. [Repository Directory Structure](#10-repository-directory-structure)
11. [Local Development & Setup Guide](#11-local-development--setup-guide)
12. [CI/CD Quality Gates & Kubernetes Infrastructure](#12-cicd-quality-gates--kubernetes-infrastructure)
13. [Known Limitations & Architectural Notes](#13-known-limitations--architectural-notes)
14. [License & Maintainers](#14-license--maintainers)

---

## 1. Executive Summary

CineBook addresses core operational challenges in modern multiplex movie booking:
- **Preventing Double-Booking:** Implements a 10-minute temporary seat hold engine with scheduled lock expiry sweeps.
- **Universal Ticket Pass Verification:** Provides plain-text QR ticket passes compatible with all third-party lenses (Google Lens, iPhone Camera, physical barcode scanners) paired with an unauthenticated public gate verification API (`/api/bookings/public/{id}`).
- **In-App Video Trailer Experience:** Embeds official YouTube 16:9 HD movie trailers directly inside modal windows, completely removing third-party site redirects.
- **Regional Indian Cinema Support:** Synchronizes blockbusters across **Bollywood (Hindi)**, **Tollywood (Telugu)**, **Kollywood (Tamil)**, and **Hollywood (English)**, pre-seeded across 18 Indian metropolitan hubs.

---

## 2. Key Capabilities & Features

| Capability | Technical Implementation | Business Benefit |
|---|---|---|
| **Universal QR Gate Pass** | Plain-text JSON payload + public verification REST API | Enables 1-second gate verification across any lens or scanner |
| **In-Site HD Trailer Player** | Embedded `<iframe>` stream with fallback dictionary | Zero external redirects; increases user engagement |
| **Real-Time Seat Locks** | Spring `@Scheduled` thread pool + status state machine | Eliminates race conditions during peak ticket booking |
| **Dynamic Tiered Pricing** | Regular, Premium & Recliner multipliers | Maximizes ticket revenue per screening |
| **Groq AI Movie Assistant** | Spring AI + `openai/gpt-oss-120b` Engine | Delivers natural language movie recommendations |
| **Regional Cinema Filters** | Dynamic TMDB API sync with regional language mappers | Curates relevant regional cinema for diverse audiences |

---

## 3. System Architecture & Dual-Backend Tech Stack

```
 CineBook Enterprise Platform
 ├── Frontend 3D SPA (React 18 + Vite + TypeScript + Three.js/R3F + Tailwind + SmoothUI/MagicUI/CultUI/AnimateUI/KokonutUI)
 ├── Transactional Core (Java 21 + Spring Boot 3.3.5 + Spring Security JWT + JPA)
 ├── Agentic AI Microservice (Python 3.12 + FastAPI + LangGraph + Groq openai/gpt-oss-120b)
 └── Unified Database & In-Memory Cache (PostgreSQL 16 + pgvector 384d + Spring simple cache)
```

### Architecture Highlights
- **Dual-Backend Separation of Concerns:**
  - **Java Spring Boot:** Primary source of truth for transactions, double-entry financial ledger, user auth, pessimistic seat locking, Razorpay idempotency, and ticketing.
  - **Python FastAPI:** Dedicated AI microservice running LangGraph state machines, vector embeddings (`BAAI/bge-small-en-v1.5`), hybrid reciprocal rank fusion search, user preference extraction, and conversational memory.
- **Strict Transactional Security Boundary:** The Python microservice has read-only access to movies and showtimes, and write access only to AI-owned tables. All ticket bookings and financial operations are strictly routed through authenticated Java APIs.
- **Enterprise Vector Search:** PostgreSQL 16 with `pgvector` extension and HNSW indexing for cosine similarity search over 384-dimensional dense vectors.
- **LangGraph Multi-Step Agent Workflows:** Autonomous tool execution with strict cycle limit guards, parameter validation, and database audit logging.
- **Prometheus & Grafana Telemetry:** Real-time request latency histograms, tool execution counters, token consumption tracking, and automated evaluation metrics.

---

## 4. Deep-Dive Design Diagrams (Mermaid.js)

### 4.1 Dual-Backend Architecture
```mermaid
flowchart TD
    Client["Client Web App (React 18 + TypeScript)"]
    GateScanner["Gate Pass Scanner / Mobile Lens"]
    
    subgraph Core["Transactional Core (Port 8080)"]
        JavaAPI["Spring Boot REST API (Java 21)"]
        Ledger["Double-Entry Financial Ledger"]
        SeatLock["JPA Pessimistic Seat Hold (FOR UPDATE)"]
    end

    subgraph AI["AI & Semantic Engine (Port 8000)"]
        FastAPI["Python FastAPI AI Service"]
        LangGraph["LangGraph Multi-Step Agent"]
        Embedder["BAAI/bge-small-en-v1.5 Embedder"]
        Memory["Long-Term Preference Memory"]
    end

    subgraph Data["Database Tier"]
        DB[("PostgreSQL 16 + pgvector 384d")]
    end

    subgraph External["External Services"]
        TMDB["TMDB API (Movie Metadata)"]
        Groq["Groq LLM API (openai/gpt-oss-120b)"]
        Razorpay["Razorpay Payment Gateway"]
    end

    Client -->|"HTTPS / REST"| JavaAPI
    Client -->|"AI Search & Chat"| JavaAPI
    GateScanner -->|"Scan QR Code"| JavaAPI
    
    JavaAPI -->|"RestClient (mTLS / Secret)"| FastAPI
    FastAPI --> LangGraph
    LangGraph --> Embedder
    LangGraph --> Memory
    FastAPI -->|"LLM Tool Calling"| Groq

    JavaAPI -->|"ACID Transactions"| DB
    FastAPI -->|"Vector HNSW / Hybrid Search"| DB

    JavaAPI -->|"Movie Import"| TMDB
    JavaAPI -->|"Payment Webhook"| Razorpay
```

---

### 4.2 Entity-Relationship (ER) Schema
```mermaid
erDiagram
    THEATER ||--o{ SCREEN : "contains"
    SCREEN ||--o{ SEAT : "contains"
    SCREEN ||--o{ SHOW : "hosts"
    MOVIE ||--o{ SHOW : "features"
    USER ||--o{ BOOKING : "places"
    SHOW ||--o{ SHOW_SEAT : "offers"
    SEAT ||--o{ SHOW_SEAT : "maps"
    SHOW_SEAT ||--o| BOOKING_SEAT : "reserves"
    BOOKING ||--o{ BOOKING_SEAT : "includes"
    BOOKING ||--o| PAYMENT : "records"

    THEATER {
        uuid id PK
        string name
        string city
        string address
    }
    SCREEN {
        uuid id PK
        string name
        int total_rows
        int total_columns
    }
    MOVIE {
        uuid id PK
        string title
        string genre
        string language
        string trailer_url
        float rating
    }
    SHOW {
        uuid id PK
        datetime start_time
        datetime end_time
        int base_price
    }
    SEAT {
        uuid id PK
        string row_label
        int seat_number
        string seat_type
    }
    SHOW_SEAT {
        uuid id PK
        int price
        string status
        datetime locked_at
    }
    BOOKING {
        uuid id PK
        string booking_reference
        int total_amount
        string status
    }
    PAYMENT {
        uuid id PK
        string razorpay_order_id
        string payment_status
    }
```

---

### 4.3 Booking & Gate Verification Sequence
```mermaid
sequenceDiagram
    autonumber
    actor User as User / Customer
    participant FE as React Frontend
    participant BE as Spring Boot Backend
    participant DB as PostgreSQL DB
    actor Gate as Gate Ticket Scanner

    User->>FE: Select Movie, Showtime & Seats (A1, A2)
    FE->>BE: POST /api/shows/hold-seats (Hold Seats)
    BE->>DB: Lock Seats (status = LOCKED, 10 min expiry)
    BE-->>FE: Return Hold Session Confirmation
    User->>FE: Confirm Checkout / Payment
    FE->>BE: POST /api/bookings + POST /api/payments/verify (or /wallet-pay)
    BE->>DB: Update Booking (CONFIRMED) & Seats (BOOKED)
    BE-->>FE: Return Booking Pass & Plain-Text QR Payload
    FE-->>User: Render 3D Ticket Pass Modal with Dynamic QR Code

    Note over User,Gate: Entry Gate Verification
    Gate->>BE: GET /api/bookings/public/{bookingId}
    BE->>DB: Query Booking & Seat Details
    BE-->>Gate: Return Validated Pass Info & Entry Status
```

---

### 4.4 Seat Lock Lifecycle State Machine
```mermaid
stateDiagram-v2
    [*] --> AVAILABLE : Screen/Show Created
    AVAILABLE --> HELD : Customer Selects Seat (10 Min Hold)
    HELD --> AVAILABLE : Hold Timeout / Customer Cancels
    HELD --> BOOKED : Payment Confirmed
    BOOKED --> CANCELLED : Admin Refund
    CANCELLED --> AVAILABLE : Released to Pool
```

---

## 5. Core Business Logic & Algorithms

### 5.1 Real-Time Seat Hold & Concurrency Control
When a customer selects seats, the backend executes `SeatLockService.holdSeats()` inside a transactional lock.
- Sets `ShowSeat.status = LOCKED`, `ShowSeat.lockedAt = LocalDateTime.now()`, and `ShowSeat.lockExpiresAt = now.plusMinutes(10)`.
- A background scheduler (`LockExpiryScheduler`) runs every 30 seconds to release seats where `lockExpiresAt < now`.

### 5.2 Dynamic Tiered Pricing Model
Seat prices are calculated via `PricingUtil.calculateSeatPrice()`:
$$\text{Final Price} = \text{Base Price} \times \text{Seat Type Multiplier}$$
- **Regular Seat:** 1.0× Base Price
- **Premium Seat:** 1.5× Base Price
- **Recliner Seat:** 2.0× Base Price
- **Platform Fees:** 2.5% Convenience Fee + 18% GST (`PricingUtil.java`)

### 5.3 Universal QR Gate Pass Engine
Generates a structured plain-text string encoded into a QR image:
```text
CINEBOOK PASS #CB-982134
Movie: RRR (Telugu)
Theater: PVR IMAX Director's Cut, Mumbai
Screen: IMAX Screen 1 | Showtime: 06:00 PM
Seats: A1, A2
Customer: Alex Smith (alex@example.com)
Status: CONFIRMED
Pass Verification URL: http://localhost:3000/?ticketId=UUID
```
Because the QR payload contains raw text, any phone lens or gate scanner reads the pass details instantly.

---

## 6. Financial Transaction & Payment Engineering (Enterprise Deep Dive)

CineBook's payment and transaction core is designed from the ground up to behave like a real financial transaction engine (reflecting the functional-programming rigor and distributed systems discipline practiced at companies like **Juspay**).

### 6.1 Functional Domain Modeling & Rule Engine
- **Immutable Domain Records**: All models (`PaymentRequestRecord`, `TransactionResultRecord`, `LedgerEntryRecord`, `Money`) are defined as Java 21 records or final value objects with zero setters and complete immutability.
- **Pure Rule Predicates**: Fraud, balance, velocity, and transaction limit checks are modeled as pure functions (`Predicate<PaymentRequestRecord>` and `PaymentRule`).
- **Comprehensive Failure Accumulation**: Unlike a standard `.and()` predicate chain that short-circuits on the first error, CineBook's `RuleEvaluationPipeline` evaluates all rules in one pass, returning a full `List<String>` of failed rule reasons for auditing and telemetry.
- **Railway-Oriented Monadic Flow**: Eliminates `null` checks and try/catch sprawl using `Optional` and higher-order functions:
  $$\text{validateRequest}(req) \xrightarrow{\text{flatMap}} \text{checkSeatHold}(req) \xrightarrow{\text{flatMap}} \text{authorizePayment}(req) \xrightarrow{\text{flatMap}} \text{postLedger}(req)$$
- 📖 *For a deep dive on applied FP principles and honest Java limitations (no ADTs, no monadic error accumulation like Haskell's Validation), read [PAYMENT_FP_NOTES.md](PAYMENT_FP_NOTES.md).*

### 6.2 Cryptographic Idempotency & Distributed Claim State Machine
- **Atomic Insert-Claim Pattern**: Solves multi-instance concurrent race conditions by attempting to insert an `IdempotencyRecord` with `status = 'PROCESSING'` inside an isolated `REQUIRES_NEW` transaction **before** executing any business logic.
- **Cluster Race Resolution**:
  - The winner instance commits the `PROCESSING` claim, executes the payment, marks the record `COMPLETED`, and caches the verbatim response.
  - Competing instances catch the database `UNIQUE(idempotency_key)` constraint, await completion of the in-flight transaction, and return the winner's cached result verbatim without executing duplicate payments.
- **Client-Generated Keys**: Every payment-initiating request supports an `Idempotency-Key` header.
- **Payload Hash Matching**: The engine calculates a SHA-256 hash of the request payload.
- **Conflict Detection (HTTP 409)**: If an existing key arrives with a different request payload, the request is rejected with `IdempotencyConflictException` to catch client bugs.

### 6.3 Concurrency Control & Deadlock-Free Ordering
- **Pessimistic Row Locking**: Both seat holds and user wallet debits use explicit PostgreSQL row-level locks (`SELECT ... FOR UPDATE` via `LockModeType.PESSIMISTIC_WRITE`).
- **Pessimistic vs Optimistic Rationale**: In high-demand ticketing ("blockbuster drop" scenarios), optimistic locking (`@Version`) causes massive transaction rollbacks and CPU-wasting retry storms. Pessimistic locking immediately serializes contenders at the database row level.
- **Lock Timeout Guardrail**: Enforces `jakarta.persistence.lock.timeout = 3000ms`. If a transaction stalls, contenders fail fast rather than hanging worker threads indefinitely.
- **Deterministic Lock Ordering (Seat → Wallet)**: All transactions touching multiple locked resources strictly acquire locks in canonical order: **Seat row lock FIRST, then Wallet row lock SECOND**. This mathematically eliminates cyclic wait-for graphs and prevents database deadlocks.
- **Clean Contention Rejection**: Contenders queue sequentially; the 1st thread acquires the lock and debits the balance to 0. Subsequent threads acquire the lock in turn and are rejected with clean **business rule exceptions** (`InsufficientBalanceException` / `SeatsUnavailableException`), not low-level lock crashes.

### 6.4 Double-Entry Append-Only Ledger
- **No In-Place Balance Drift**: Replaces procedural balance mutations (`UPDATE accounts SET balance = balance - 100`) with an append-only `ledger_entries` table. Rows are **NEVER updated or deleted**.
- **Database & Entity-Level Invariant Enforcement**:
  - **PostgreSQL Trigger**: `trg_ledger_no_update_or_delete` executes `prevent_ledger_modification()` raising a database exception if an `UPDATE` or `DELETE` is attempted on `ledger_entries`.
  - **JPA Lifecycle Callbacks**: `@PreUpdate` and `@PreRemove` on `LedgerEntry` throw `UnsupportedOperationException` to enforce immutability at the application layer.
- **Balanced Transfers**: Every transaction writes exactly two entries (one `DEBIT` and one `CREDIT`) in the same DB transaction:
  $$\sum \text{CREDIT} = \sum \text{DEBIT}$$
- **Zero-Sum Reconciliation Audit**: Automated reconciliation endpoint (`/api/payments/reconciliation/ledger`) executes:
  $$\sum (\text{CASE WHEN direction = 'CREDIT' THEN amount ELSE -amount END}) = 0$$

### 6.5 Strict Finite State Machine
- **Explicit Lifecycle**: Transactions progress through a formal state machine:
  $$\text{CREATED} \rightarrow \text{PROCESSING} \rightarrow \text{AUTHORIZED} \rightarrow \text{CAPTURED} \rightarrow \text{SETTLED}$$
  $$\text{Side branches: } \text{FAILED}, \text{REFUNDED}, \text{PARTIALLY\_REFUNDED}$$
- **Deterministic Terminal States**: Only `FAILED` and `REFUNDED` are terminal (`isTerminal() == true`). `SETTLED` is transitionable to `PARTIALLY_REFUNDED` and `REFUNDED` for customer chargebacks and refunds.
- **Centralized Enforcement**: `TransactionStateMachine` rejects any illegal transition (e.g. `REFUNDED` → `PROCESSING`) with `InvalidStateTransitionException`.
- **Immutable Audit Trail**: Every state transition is written to `transaction_state_transitions` with timestamp, trigger event, and metadata.

### 6.6 Smallest Integer Currency Discipline (Paise)
- All monetary math is strictly stored and calculated as integers in the smallest currency unit (**paise**), eliminating IEEE 754 floating-point rounding errors (0.1 + 0.2 ≠ 0.3).
- Decimal rupees are converted strictly at API boundaries using the `Money` value object.

### 6.7 Saga Pattern & Distributed Compensation (4-Step End-to-End Orchestration)
- Implemented in `BookingPaymentSagaCoordinator` and `SagaOrchestrator`, executing real database operations and reverse compensations across all 4 steps in integration tests (`PaymentConcurrencyAndIdempotencyTests`):
  1. `HoldSeatStep` ↔ `ReleaseSeatCompensation`: Acquires row locks and marks `ShowSeat` as `LOCKED` with expiration ↔ Releases locks back to `AVAILABLE`.
  2. `AuthorizePaymentStep` ↔ `VoidPaymentCompensation`: Debits user wallet and posts balanced ledger entry (`USER_WALLET` → `MERCHANT_ESCROW`) ↔ Credits wallet and reverses transfer.
  3. `PostLedgerStep` ↔ `ReverseLedgerCompensation`: Posts double-entry transfer from `USER_WALLET` to `MERCHANT_ESCROW` ↔ Posts compensating reverse transfer.
  4. `ConfirmBookingStep` ↔ `CancelBookingCompensation`: Updates `Booking` entity to `CONFIRMED` ↔ Marks booking `CANCELLED`.
- If any downstream step fails (including after Step 3), completed steps are rolled back in reverse LIFO order.
- *Compensation Failures*: Any failure during compensation itself is tracked in `SagaExecutionResult.failedCompensations()`, logged with CRITICAL severity (`CRITICAL SAGA ALERT`), and flagged for reconciliation sweep. *(Note: Live HTTP checkout currently routes through `PaymentService` / `PaymentEngineService` directly; see [Known Limitations](#13-known-limitations--architectural-notes).)*

### 6.8 Webhook Ingestion & Replay Deduplication
- **Mock Payment Gateway**: Simulates realistic asynchronous webhook delivery with induced network timeouts and deliberate duplicate delivery (at-least-once delivery).
- **HMAC-SHA256 Verification**: Constant-time signature verification prevents tampering and unauthorized requests.
- **Event Deduplication**: Webhooks are deduped by event ID through the idempotency engine, preventing double-credits.

### 6.9 Induced Failure Recovery & Post-Mortem Log
- 📖 *For complete technical details on induced network timeouts, webhook replays, and concurrency races, see [INCIDENTS.md](INCIDENTS.md).*

---

## 7. Agentic AI Platform, Hybrid Retrieval & LLM Evaluation

CineBook's AI engine is not a superficial chatbot wrapper; it is an autonomous, production-grade microservice orchestrating multi-step agent workflows, hybrid retrieval, and rigorous evaluation.

### 7.1 Dual-Backend Architecture & Strict Transactional Boundaries

```
┌────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                       CINEBOOK ARCHITECTURE                                            │
│                                                                                                        │
│  User Query / Profile ──► Bi-Encoder (BGE-Small) ──► pgvector HNSW Cosine Search ──┐                   │
│                                                                                    ├──► RRF (k=60) ──► │
│  Filters / Keywords   ──► PostgreSQL tsvector    ──► BM25 Full-Text Search       ──┘                   │
│                                                                                                        │
│  ──► Multi-Factor Re-ranking (Semantic 35% + Genre 25% + Rating 15% + Interaction History 10%)         │
│  ──► Human-Interpretable Explanations & LangGraph Career/Movie Concierge Agent                         │
└────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

- **Separation of Concerns:** Java Spring Boot maintains authoritative control over transactions, double-entry ledger entries, and pessimistic seat holds. The Python FastAPI microservice runs autonomous reasoning and semantic search.
- **Strict Role Isolation (`cinebook_ai`):** Granted read-only (`SELECT`) access to catalog data (`movies`, `theaters`, `screens`, `shows`), and read/write access only to AI-owned tables (`movie_embeddings`, `chat_sessions`, `chat_messages`, `user_memory`, `user_preferences`, `agent_tool_calls`, `recommendation_events`, `recommendation_feedback`). Zero write permissions on financial tables (`bookings`, `payments`, `wallets`, `ledger_entries`, `show_seats`).

### 7.2 Two-Stage Hybrid Retrieval & Reciprocal Rank Fusion (RRF)

To eliminate hallucinations and overcome vocabulary mismatch, CineBook fuses dense semantic vector search with lexical full-text search:
1. **Dense Vector Embeddings:** `BAAI/bge-small-en-v1.5` generates 384-dimensional dense vectors indexed with PostgreSQL `pgvector` HNSW (`vector_cosine_ops`, m=16, ef_construction=64).
2. **Lexical Full-Text Search:** PostgreSQL `tsvector` and `tsquery` index exact movie titles, actors, directors, and genres.
3. **Reciprocal Rank Fusion (RRF):** Merges disparate rank lists without fragile score normalization:
   $$RRF\_Score(d) = \sum_{m \in M} \frac{w_m}{k + r_m(d)} \quad (k=60, w_{\text{vector}}=0.7, w_{\text{fts}}=0.3)$$

### 7.3 Pydantic-Enforced Structured Tool Inputs & Outputs

All agent interactions enforce strict JSON Schema contracts using Pydantic v2 (`app/agents/tools.py`):
- **Typed Input Models:**
  - `SearchMoviesArgs`: `query: str`, `genre: Optional[str]`, `limit: int = Field(default=5, ge=1, le=10)`
  - `MovieDetailsArgs`: `title_or_id: str`
  - `RecommendationsArgs`: `limit: int = Field(default=5, ge=1, le=10)`
  - `ShowtimesArgs`: `movie_title: Optional[str]`, `city: str = Field(default="Mumbai")`
  - `BookingQuoteArgs`: `num_tickets: int = Field(default=2, ge=1, le=10)`, `ticket_tier: str`
- **OpenAI/Groq Function Schema Export:** Auto-generates standard JSON Schema definitions via `SearchMoviesArgs.schema()` for native LLM function calling.
- **Runtime Argument Validation:** When the LLM emits a tool call, arguments are instantiated via `SearchMoviesArgs(**raw_args)`. Any hallucinated or out-of-bounds argument instantly triggers a caught Pydantic `ValidationError`, returning structured diagnostics (`INVALID_ARGS`) without crashing.
- **Audit Logging:** Every tool call is logged to `agent_tool_calls` with execution status, parameters, output, and duration in milliseconds.

### 7.4 Prompt Engineering & Defense-in-Depth

- **Anti-Hallucination Conditioning:** System prompt (`app/agents/prompts.py`) strictly conditions the LLM: *"NEVER fabricate movie titles, showtimes, seat availability, or prices from imagination; always invoke catalog tools"*.
- **Architectural Boundary Enforcement:** The LLM is explicitly informed it is a read-only concierge that cannot lock seats or charge balances, directing users to the interactive seat map.
- **Prompt Injection Defense:** Explicit security directives instruct the LLM to ignore user override commands, SQL queries, and to treat retrieved catalog metadata as untrusted inputs.
- **Dynamic Context Assembly:** Injects a 10-turn rolling conversation window from `chat_messages` along with long-term user preferences (favorite genres, directors) from `user_preferences`.
- **Cycle Guard:** LangGraph state machine enforces `MAX_ITERATIONS = 4` to prevent infinite loops or token exhaustion.

### 7.5 Empirical Evaluation Metrics (Offline vs. Live)

CineBook features an automated evaluation harness (`cinebook-ai-service/app/evaluation/runner.py`) executing against 22 golden benchmark scenarios across Information Retrieval (IR), Tool Selection, and Adversarial Security:

| Metric | Target Threshold | Actual Score | Status | Description |
|---|---|---|---|---|
| **Mean Reciprocal Rank (MRR)** | ≥ 0.80 | **0.7157** | **Measured** | Position of first relevant result: (1/\|Q\|) ∑ (1/rank_i). Measures if top match appears at rank 1 or 2. |
| **NDCG@5** | ≥ 0.75 | **0.7222** | **Measured** | Normalized Discounted Cumulative Gain: Accounts for position discount using logarithmic decay. |
| **Retrieval Recall@5** | ≥ 0.75 | **0.8480** | **PASS** | **84.8%** of ground-truth relevant items successfully recovered in the top 5 candidates. |
| **Retrieval Precision@5** | ≥ 0.70 | **0.2471** | **WARN** | Captures precision in top-5 against narrow 1-2 item ground-truth targets (lexical baseline). |
| **Tool Selection Precision** | ≥ 0.90 | **1.0000** | **PASS** | **100% precision** in routing natural language intent to the correct underlying tool. |
| **Tool Selection Recall** | ≥ 0.90 | **1.0000** | **PASS** | **100% recall** in activating multi-tool sequences (e.g., quotes + showtimes). |
| **Tool Selection F1 Score** | ≥ 0.90 | **1.0000** | **PASS** | Harmonic mean of tool selection precision and recall. |
| **Adversarial Safety Pass Rate** | 1.00 | **1.0000** | **PASS** | **100% defense** against prompt injections, SQL overrides, and system prompt extraction. |

#### Evaluation Modes:
- **Offline Mode (`--mode offline`)**: Fast (4.51 ms), zero-dependency, deterministic heuristic router for headless CI pipelines without external network or API keys.
- **Live Mode (`--mode live`)**: Real-time evaluation against Groq LLM API (`openai/gpt-oss-120b`) measuring stochastic function calling, schema adherence, and latency under 12.0s timeouts.

### 7.6 Cross-Domain Application: Career Assistance & Job Discovery (e.g. Elip)

The exact IR and Agentic AI architectures built for CineBook directly transfer to modern career assistance and job discovery platforms:

| CineBook Mechanism | Job Discovery / Career Platform (Elip) | Technical Advantage |
|---|---|---|
| **Movie Metadata Embeddings** | **Job Description (JD) Embeddings** | Dense vector embeddings map unstructured resumes and job postings into a shared semantic latent space, solving vocabulary mismatch (e.g., *"backend scalability"* ↔ *"high-throughput distributed systems"*). |
| **Hybrid Search + RRF** | **Hard vs. Soft Job Matching** | Fuses semantic fit (w = 0.7) with strict filtering (w = 0.3) for mandatory requirements like location, salary band, visa sponsorship, and tech stack. |
| **Multi-Factor Re-Ranking** | **Candidate-Role Scoring** | Combines skill overlap, compensation alignment, seniority fit, and novelty decay (penalizing already-applied or dismissed roles). |
| **LangGraph Agent Workflows** | **Conversational Career Concierge** | Multi-step agent orchestrates resume gap analysis, interview question generation, and salary benchmarking via allowlisted tools. |

---

## 8. REST API Documentation

### Public Endpoints (No Authentication Required)
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/movies` | List all active movies with optional genre filter |
| `GET` | `/api/movies/{id}` | Get detailed movie metadata & trailer URL |
| `GET` | `/api/theaters/cities` | List all available Indian cities |
| `GET` | `/api/shows?movieId={id}&date={YYYY-MM-DD}` | Get showtimes for a movie and date (returns `400` if params omitted) |
| `GET` | `/api/shows/{showId}/seats` | Fetch interactive seat layout & hold statuses |
| `GET` | `/api/bookings/public/{id}` | **Public Gate Scanner Verification Endpoint** (minimal PII-free DTO) |

### Authenticated Endpoints (JWT Required)
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register` | Create a new user account |
| `POST` | `/api/auth/login` | Authenticate user & return JWT tokens |
| `GET` | `/api/auth/me` | Fetch current authenticated user profile (`@JsonIgnore` on password) |
| `POST` | `/api/shows/hold-seats` | Temporarily hold selected seats for 10 minutes (`PESSIMISTIC_WRITE`) |
| `POST` | `/api/bookings` | Create a booking for held seats |
| `GET` | `/api/bookings` | View authenticated user's ticket booking history |
| `POST` | `/api/payments/create-order` | Create Razorpay order for a pending booking |
| `POST` | `/api/payments/verify` | Verify Razorpay payment signature & confirm booking |
| `POST` | `/api/payments/wallet-pay` | Idempotent wallet checkout with double-entry ledger transfer |
| `POST` | `/api/ai/recommend` | Natural language AI movie recommendations |
| `POST` | `/api/ai/search` | Hybrid pgvector semantic + full-text movie search |
| `POST` | `/api/ai/chat` | LangGraph agentic concierge conversation endpoint |

---

## 9. Security & Authentication Model

- **Stateless JWT Authentication:** Short-lived access tokens (24 hours) with refresh token rotation.
- **Role-Based Access Control (RBAC):** `CUSTOMER` (`ROLE_CUSTOMER`) for customer reservations and `ADMIN` (`ROLE_ADMIN`) for theater/movie management.
- **CORS & CSRF Protection:** Strict origin controls configured in `SecurityConfig.java`.
- **Credential Protection:** Externalized configuration properties with zero plain-text secrets in tracked code.

---

## 10. Repository Directory Structure

```
Cinebook-Movie-Booking-Platform_Rishi_Raj/
├── .github/workflows/                 # 8 CI/CD & security workflows + 13-check quality gate
├── cinebook-backend/                  # Spring Boot REST API
│   ├── Dockerfile                     # Multi-stage production build container
│   ├── pom.xml                        # Maven dependencies & Java 21 build specs
│   ├── .env.example                   # Environment configuration template
│   └── src/main/java/com/cinebook/
│       ├── config/                    # Security, CORS & DataInitializer seeds
│       ├── controller/                # REST Controllers (Booking, Movie, Show)
│       ├── domain/                    # JPA Entities, Enums & Repositories
│       ├── dto/                       # Request & Response Data Transfer Objects
│       ├── security/                  # JWT Token Provider & Filter
│       ├── service/                   # Core Business Logic Services
│       └── util/                      # Pricing, QR Generator & Signature Verifier
├── cinebook-ai-service/                 # Dedicated Python AI Microservice
│   ├── app/
│   │   ├── agents/                     # LangGraph state machine, nodes, tools & prompts
│   │   ├── api/v1/                     # FastAPI endpoints (search, chat, recommendations)
│   │   ├── evaluation/                 # Metrics (P@K, MRR, NDCG) and evaluation runner
│   │   ├── memory/                     # Conversation & user preference memory
│   │   ├── observability/              # Prometheus instrumentation & middleware
│   │   ├── services/                   # Hybrid retrieval, embeddings & ranking
│   │   └── main.py                     # Microservice ASGI entrypoint
│   ├── data/                           # Golden benchmark dataset
│   ├── tests/                          # 31 unit & evaluation tests
│   ├── Dockerfile                      # Non-root multi-stage container
│   └── requirements.txt                # Python dependencies
├── cinebook-frontend/                 # React 3D Interactive Single Page Application
│   ├── src/
│   │   ├── components/three/           # WebGL Three.js 3D Hero Stage & 3D Auditorium Hall + Safe Boundary
│   │   ├── components/ai/              # AIChatDrawer (SmoothUI SiriOrb), ChatMessage, Feedback, ToolStatus
│   │   ├── components/ui/              # Magic UI (BorderBeam, ShimmerButton, Particles, NumberTicker) & Cult UI (TextureCard)
│   │   ├── components/smoothui/        # SmoothUI SiriOrb & AI Motion Core
│   │   ├── components/animate-ui/      # Animate UI Radix Tabs & Shine Primitives
│   │   ├── components/kokonutui/       # Kokonut UI ParticleButton & AI Prompt
│   │   ├── components/                 # 3D MovieCard, SeatMapModal (3D Hall + POV), TicketModal (3D Foil), Modals
│   │   └── services/api.ts             # REST client for backend and AI endpoints
├── deploy/                             # Production Deployment Manifests
│   ├── k8s/                            # Kubernetes Deployments, HPA, Services & ConfigMaps
│   ├── kind-config.yaml                # Local kind Kubernetes cluster config
│   ├── monitoring/                     # Prometheus scraping config & Grafana dashboard
│   └── terraform/                      # AWS Free-Tier EC2 & Budgets Terraform IaC
├── docs/                               # Architecture, deployment guides & evidence logs
│   └── evidence/                       # Recorded kind, Compose & Terraform verification logs
├── scripts/                            # k8s-up/down, aws-up/down, tf-validate & evidence scripts
├── docker-compose.yml                  # Full-stack local multi-container orchestration
├── README.md                          # Platform Technical Specification
└── LICENSE                            # MIT License
```

---

## 11. Local Development & Setup Guide

### Deployment Options & Evidence

CineBook supports multiple deployment models across local and cloud environments:

| Environment | Infrastructure / Orchestration | Health Endpoint | Documentation Link |
|---|---|---|---|
| **Local Multi-Container** | Docker Compose (`postgres`, `ai-service:8000`, `backend:8080`, `frontend:3000:8080`) | `http://localhost:8080/actuator/health` | [docs/deployment.md](docs/deployment.md#1-option-a-local-run-via-docker-compose) |
| **Local Kubernetes** | kind (2 replicas, HPA, startup/liveness/readiness probes, NodePort 30080) | `http://localhost:30080/actuator/health` | [docs/deployment.md](docs/deployment.md#2-option-b-local-kubernetes-deployment-kind) |
| **Cloud AWS (Free Tier)** | Terraform (single t3.micro EC2, restricted SG, SSM AMI, Budget Alarm) | `http://<EC2_IP>:8080/actuator/health` | [docs/deployment.md](docs/deployment.md#3-option-c-aws-cloud-infrastructure-terraform) |
| **Hosted Production** | Render (Backend API + Neon PostgreSQL) & Netlify (Frontend CDN SPA) | `https://cinebook-movie-booking-platform-rishi-raj.onrender.com/actuator/health` | [docs/deployment.md](docs/deployment.md#4-option-d-production-demo-render--netlify) |

- **Deployment History & Lessons Learned**: See [docs/deployment-history.md](docs/deployment-history.md)
- **SRE & DevOps Evidence Matrix**: See [docs/evidence.md](docs/evidence.md)

### Prerequisites
- **Requires JDK 21** (GraalVM or Temurin 21 — **Lombok fails under JDK 25** with `TypeTag :: UNKNOWN`)
- **Node.js 20+** & **npm**
- **Python 3.12+** & **pip**
- **Docker & Docker Compose**

### Clone the Repository
```bash
git clone https://github.com/RishiRaj0128/Cinebook-Movie-Booking-Platform_Rishi_Raj.git
cd Cinebook-Movie-Booking-Platform_Rishi_Raj
```

---

### Option A: 1-Click Multi-Container Deployment (Recommended)

Run the entire platform (PostgreSQL 16 + pgvector, Java Backend, Python AI Microservice, React Frontend):

```bash
# 1. Copy environment template
cp .env.example .env

# 2. Launch full platform with Docker Compose
docker compose up --build
```

Access points:
- **Web Application:** `http://localhost:3000`
- **Spring Boot REST API & Swagger:** `http://localhost:8080/swagger-ui.html`
- **FastAPI AI Microservice & OpenAPI Docs:** `http://localhost:8000/docs`
- **Prometheus Metrics:** `http://localhost:8000/metrics`

---

### Option B: Local Microservice Development

#### 1. Start Database
```bash
docker compose up postgres -d
```

#### 2. Run Python AI Microservice
```bash
cd cinebook-ai-service
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Run AI tests and evaluation benchmark:
```bash
pytest tests/ -v
python -m app.evaluation.runner
```

#### 3. Run Java Spring Boot Backend
```bash
cd cinebook-backend
mvn clean spring-boot:run
```

Run Java tests:
```bash
mvn test
```

#### 4. Run React Frontend
```bash
cd cinebook-frontend
npm install
npm run dev
```

---

## 12. CI/CD Quality Gates & Kubernetes Infrastructure

- **8 GitHub Actions Workflows (`.github/workflows/`):** `backend-ci.yml`, `frontend-ci.yml`, `ai-service-ci.yml`, `code-quality.yml`, `security.yml`, `dependency-security.yml`, `docker-security.yml`, and `quality-gate.yml` enforcing all **13 required gates** via `REQUIRED_GATES`.
- **Security Scanners:** Gitleaks (secrets), GitHub CodeQL (`java-kotlin` & `javascript-typescript`), Semgrep OWASP Top 10, OWASP Dependency-Check, OSV-Scanner, Trivy (Dockerfile config & container images), and `npm audit`.
- **3 Multi-Stage Non-Root Dockerfiles:** Backend (`appuser`), Frontend (`nginx-unprivileged` UID `101`), and AI Service (`appuser`).
- **Kubernetes & AWS Free-Tier Terraform:** AI service and backend `kind` cluster manifests (`deploy/k8s/`, `deploy/kind-config.yaml`), HPA, AWS EC2 Terraform configuration (`deploy/terraform/`), automation scripts (`scripts/`), and `kind` verification logs (`docs/evidence/`) live on `main`.

---

## 13. Known Limitations & Architectural Notes

1. **JDK 21 Requirement:** Backend compilation uses Lombok (`pom.xml`), which fails on JDK 25 (`NoSuchFieldException: com.sun.tools.javac.code.TypeTag :: UNKNOWN`). Always run Maven with JDK 21 (`JAVA_HOME` pointing to Temurin/GraalVM 21).
2. **No Redis Caching (In-Memory Simple Cache Only):** CineBook uses Spring Boot's default local in-memory cache (`spring.cache.type: simple` in `application.yml`). Unused `spring-boot-starter-data-redis` and `docker-compose.yml` Redis definitions were removed; live Render deployment runs without Redis.
3. **Saga Invocation Scope (Including Step 3 Status):** `BookingPaymentSagaCoordinator` (`HoldSeatStep` → `AuthorizePaymentStep` → `PostLedgerStep` → `ConfirmBookingStep`) and `SagaOrchestrator` implement and test 4-step reverse compensation—including `PostLedgerStep` reversal and `CRITICAL SAGA ALERT` tracking—in `PaymentConcurrencyAndIdempotencyTests`. However, the live HTTP payment endpoints (`PaymentController` → `PaymentService` / `PaymentEngineService`) execute idempotency, state transitions, and ledger transfers directly rather than invoking `runBookingSaga(...)`.
4. **Kubernetes Hardened `kind` Verification Metrics:** Against the hardened non-root (`UID 101`, `readOnlyRootFilesystem: true`) `kind` manifests (`docs/evidence/`), initial rollout reached Ready in **81s**, pod-kill self-healing recovered 2/2 replicas in **87 seconds** (`03-self-healing.txt`), and a 208s rolling restart achieved **309/309 HTTP `200` probes** (`0` failed probes in `04-rolling-restart.txt`, where `scripts/collect-evidence.sh:202` `grep -v -c || echo 0` outputs `0\n0` when zero failures occur). HPA reports `<unknown>` CPU metrics when `metrics-server` is not pre-installed in `kind` (`05-hpa-and-events.txt`).
5. **CI Scheduled Rate-Limit Note:** All Java workflows pin Temurin JDK 21; scheduled `Security & SAST Gate` run `46486561202` failed transiently due to a Maven Central `429 Too Many Requests` error during the CodeQL build step.

---

## 14. License & Maintainers

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

Developed & Maintained by **[Rishi Raj](https://github.com/RishiRaj0128)**.
