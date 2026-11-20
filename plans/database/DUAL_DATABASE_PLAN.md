# 📋 Local SQLite & Production Supabase Dual-Database Architecture Plan

> **Scope Note**: This entire implementation applies **strictly to `E:\backend`**. The `E:\E Commerce` folder will **NOT** be touched.

---

## 🎯 Objective & Requirements

1. **Local Development**:
   - Use a fast, self-contained **SQLite** database (`./data/local.sqlite`).
   - Does **not** require internet or remote Supabase network latency.
   - Zero-risk of accidental deletions or corruptions to live production data.

2. **Production**:
   - Use **Supabase (PostgreSQL)** via `DATABASE_URL` / Supabase Cloud.
   - Real-time cloud database, secure, production-grade scalability.

3. **Single-Command Schema Push**:
   - Whenever any table or column is added/modified locally, running **one single command** (e.g. `npm run db:push`) will instantly apply those changes to Supabase PostgreSQL without writing manual SQL migration scripts.

4. **Zero Downtime / Seamless Route Compatibility**:
   - Existing Express controllers and routes (which use `@supabase/supabase-js` or `db`) must run seamlessly without breaking.

---

## 🔍 Technical Analysis & Core Challenge

### The Problem with `@supabase/supabase-js`
Currently, the backend has ~15 route files (`auth`, `products`, `orders`, `cart`, `wishlist`, `addresses`, `profile`, `admin`) that make calls like:
```javascript
const { data, error } = await supabase
  .from("products")
  .select("*")
  .eq("status", "active");
```
- `@supabase/supabase-js` is an HTTP PostgREST client that connects to Supabase Cloud over HTTPS (`https://teylhzljunyagwlagrrh.supabase.co`).
- **It cannot directly connect to or query a local `.sqlite` file on disk.**

### The Solution: Drizzle ORM + Smart Database Adapter
The backend already has **Drizzle ORM** (`drizzle-orm`, `drizzle-kit`, `pg`, `drizzle.config.js`, `db/schema.js`) installed. Drizzle is a modern, lightweight ORM that natively supports **both** PostgreSQL and SQLite!

By pairing Drizzle with a lightweight compatibility adapter for existing Supabase calls:
1. **Schema is defined once** in Drizzle.
2. `drizzle-kit push` connects to Supabase PostgreSQL and pushes all table and column changes with **1 command**.
3. A local SQLite database is managed locally via `better-sqlite3`.
4. An environment switch (`DB_MODE=local` vs `DB_MODE=production`) automatically routes queries to SQLite in development and Supabase in production.

---

## 🏗️ Architecture Overview

```mermaid
flowchart TD
    subgraph EnvConfig ["Environment Configuration (.env)"]
        ENV["DB_MODE = local | production"]
    end

    subgraph SchemaLayer ["Single Source of Truth: Drizzle Schema"]
        SCH["backend/db/schema.js<br/>(Tables, Columns, Relations, Constraints)"]
    end

    subgraph PushSync ["Single-Command Schema Synchronization"]
        CMD_LOC["npm run db:push:local"]
        CMD_PROD["npm run db:push (or db:push:prod)"]
        DK["Drizzle Kit Engine"]
    end

    subgraph LocalDev ["Local Environment (DB_MODE=local)"]
        SQLITE_CLIENT["better-sqlite3 Driver"]
        SQLITE_DB[("backend/data/local.sqlite<br/>(Local File on Disk)")]
        ADAPTER["Local Supabase Client Adapter<br/>(Translates .from().select() to SQLite)"]
    end

    subgraph ProdEnv ["Production Environment (DB_MODE=production)"]
        PG_CLIENT["pg (node-postgres) Driver"]
        SUPA_REST["@supabase/supabase-js Client"]
        SUPABASE_CLOUD[("Supabase Cloud PostgreSQL<br/>aws-1-ap-southeast-1.pooler.supabase.com")]
    end

    SCH --> DK
    CMD_LOC --> DK --> SQLITE_DB
    CMD_PROD --> DK --> SUPABASE_CLOUD

    ENV -->|local| ADAPTER --> SQLITE_CLIENT --> SQLITE_DB
    ENV -->|production| SUPA_REST --> SUPABASE_CLOUD
    ENV -->|production| PG_CLIENT --> SUPABASE_CLOUD
```

---

## 📦 Required Dependencies

In `E:\backend`:
```bash
# SQLite local driver
npm install better-sqlite3

# Ensure drizzle-orm and drizzle-kit are up to date
npm install drizzle-orm pg
npm install -D drizzle-kit
```

> **Note**: `better-sqlite3` is a fast C++ compiled SQLite3 engine for Node.js. It requires no server daemon or Docker container.

---

## 🛠️ Step-by-Step Implementation Plan

### Step 1: Environment Variables Configuration (`.env`)
Add clear mode switching flags to `E:\backend\.env`:

```env
# ==========================================
# DATABASE MODE CONFIGURATION
# ==========================================
# Options: 'local' (SQLite) or 'production' (Supabase PostgreSQL)
DB_MODE=local

# Local SQLite storage path
SQLITE_DB_PATH=./data/local.sqlite

# Supabase Production PostgreSQL (Direct Connection / Pooler)
DATABASE_URL="postgresql://postgres.teylhzljunyagwlagrrh:Rishbh123412@aws-1-ap-southeast-1.pooler.supabase.com:6543/postgres"

# Supabase REST / Auth Keys (Used when DB_MODE=production)
SUPABASE_URL=https://teylhzljunyagwlagrrh.supabase.co
SUPABASE_ANON_KEY=...
SUPABASE_SERVICE_KEY=...
```

---

### Step 2: Drizzle Dual-Dialect Schema & Config

#### 2.1 Schema Definition (`backend/db/schema.js`)
We will ensure all current tables are properly mapped:
- `products`, `product_variants`, `variant_sizes`, `variant_images`, `variant_value_pivot`
- `product_descriptions`, `product_inventory`, `product_policies`, `product_shipping`, `product_tax`, `product_seo`, `product_filters`
- `profiles`, `user_details`, `addresses`
- `orders`, `order_items` (including new JSONB/text fields: `notes`, `timeline`, `shipment`, `refunds`)
- `cart`, `wishlist`, `variables`, `variable_values`

#### 2.2 Drizzle Configuration (`backend/drizzle.config.js`)
Configured to seamlessly target either Supabase PostgreSQL or local SQLite depending on the active script:

```javascript
const { defineConfig } = require("drizzle-kit");
require("dotenv").config();

const isLocal = process.env.DRIZZLE_TARGET === "local" || process.env.DB_MODE === "local";

module.exports = defineConfig(
  isLocal
    ? {
        schema: "./db/schema.js",
        out: "./drizzle/sqlite",
        dialect: "sqlite",
        dbCredentials: {
          url: process.env.SQLITE_DB_PATH || "./data/local.sqlite",
        },
      }
    : {
        schema: "./db/schema.js",
        out: "./drizzle/postgres",
        dialect: "postgresql",
        dbCredentials: {
          url: process.env.DATABASE_URL,
          ssl: { rejectUnauthorized: false },
        },
      }
);
```

---

### Step 3: Dual Connection Manager (`backend/db/index.js`)

Create a smart DB factory that exports the appropriate database instance:

```javascript
const path = require("path");
const fs = require("fs");
require("dotenv").config();

const dbMode = process.env.DB_MODE || "local";

let db;
let client;

if (dbMode === "production") {
  // Production: PostgreSQL (Supabase)
  const { drizzle } = require("drizzle-orm/node-postgres");
  const { Pool } = require("pg");
  const schema = require("./schema");

  const pool = new Pool({
    connectionString: process.env.DATABASE_URL,
    ssl: { rejectUnauthorized: false },
  });

  db = drizzle(pool, { schema });
  client = pool;
  console.log("⚡ [Database] Connected to Supabase Cloud (PostgreSQL)");
} else {
  // Local: SQLite (better-sqlite3)
  const Database = require("better-sqlite3");
  const { drizzle } = require("drizzle-orm/better-sqlite3");
  const schema = require("./schema");

  const dbDir = path.resolve(__dirname, "../data");
  if (!fs.existsSync(dbDir)) fs.mkdirSync(dbDir, { recursive: true });

  const sqlitePath = path.resolve(dbDir, "local.sqlite");
  const sqlite = new Database(sqlitePath);
  
  // Enable foreign keys and WAL mode for high performance
  sqlite.pragma("journal_mode = WAL");
  sqlite.pragma("foreign_keys = ON");

  db = drizzle(sqlite, { schema });
  client = sqlite;
  console.log(`📁 [Database] Using Local SQLite file: ${sqlitePath}`);
}

module.exports = { db, client, dbMode };
```

---

### Step 4: Supabase Client Adapter (`backend/config/supabase/index.js`)

To prevent rewriting ~15 existing route files, we enhance `config/supabase/index.js` with an **isomorphic adapter**:
1. When `DB_MODE === 'production'`:
   - Returns the standard `@supabase/supabase-js` client connected to Supabase Cloud.
2. When `DB_MODE === 'local'`:
   - Returns a **Local Query Adapter** executing against local SQLite using queries compatible with `.from().select().eq().order().limit().insert().update().delete().single()`.
   - All existing controllers continue working with **zero modifications**!

---

### Step 5: The "One Command" Sync Commands in `package.json`

Add the following commands to `backend/package.json`:

```json
"scripts": {
  "start": "node server.js",
  "dev": "node --watch server.js",
  
  "db:push:local": "cross-env DRIZZLE_TARGET=local drizzle-kit push",
  "db:push": "cross-env DRIZZLE_TARGET=prod drizzle-kit push",
  "db:push:prod": "cross-env DRIZZLE_TARGET=prod drizzle-kit push",
  
  "db:seed:local": "node scripts/seed-local-db.js",
  "db:sync-from-supabase": "node scripts/sync-from-supabase-to-sqlite.js"
}
```

### 🚀 How the Commands Work in Practice:

| Scenario | Command to Run | What Happens |
| :--- | :--- | :--- |
| **Push local changes to Supabase** | `npm run db:push` | Drizzle Kit reads `db/schema.js`, compares it with the live Supabase PostgreSQL database, and immediately creates/alters tables and columns with **1 single command**! |
| **Update local SQLite schema** | `npm run db:push:local` | Applies any table/column additions immediately to `./data/local.sqlite`. |
| **First-time setup of local DB** | `npm run db:sync-from-supabase` | Downloads current categories, products, and admin settings from Supabase into your local SQLite so you don't start with an empty store. |

---

### Step 6: Initial Data Sync Script (`scripts/sync-from-supabase-to-sqlite.js`)

When developers start on local SQLite, it starts blank. This script connects to Supabase once via `@supabase/supabase-js`, pulls:
1. `categories` & `variables`
2. `products`, `product_variants`, `variant_sizes`, `variant_images`, `product_descriptions`
3. Admin user profiles
And inserts them into `./data/local.sqlite`.

Developers can work completely offline with full mock and store data!

---

## 🛡️ Safety & Scope Checklist

| Item | Status / Plan |
| :--- | :--- |
| **`E:\E Commerce` Folder** | ❌ **STRICTLY UNTOUCHED** (No files or configs modified) |
| **`E:\admin\admin` (Admin Panel)** | ✅ Stays 100% compatible; talks to `http://localhost:5000/api` |
| **`E:\frontend` (Customer Storefront)** | ✅ Stays 100% compatible; talks to `http://localhost:5000/api` |
| **`E:\backend`** | ✅ Isolated updates to `db/`, `config/supabase/`, `drizzle.config.js`, and `package.json` |

---

## 📋 Execution Roadmap Summary

1. **Phase 1: Dependencies**: Install `better-sqlite3` and `cross-env` in `E:\backend`.
2. **Phase 2: Configuration**: Setup `drizzle.config.js` and `.env` flags (`DB_MODE=local`).
3. **Phase 3: Connection Layer**: Update `db/index.js` to branch between PostgreSQL and SQLite.
4. **Phase 4: Adapter Layer**: Implement SQLite adapter in `config/supabase/index.js` so all existing routes run without breaking.
5. **Phase 5: Single-Command Push**: Add `npm run db:push` to `package.json` and test pushing a test column/table to Supabase.
6. **Phase 6: Verification**:
   - Start backend in `local` mode (`npm run dev`) and test product listing, cart, and orders.
   - Run `npm run db:push` and verify Supabase PostgreSQL receives the schema update.

