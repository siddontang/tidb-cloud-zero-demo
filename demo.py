#!/usr/bin/env python3
"""
TiDB Cloud Zero — AI Agent Demo
================================
Spin up an instant database and run 3 real-world AI agent scenarios.

Usage:
    python demo.py                          # Full interactive demo
    python demo.py --scenario memory        # Run only agent memory demo
    python demo.py --scenario rag           # Run only RAG pipeline demo
    python demo.py --scenario tasks         # Run only task queue demo
"""

import json
import sys
import time
import argparse
import requests

INVITATION_CODE = "TIPLANET"
API_URL = "https://zero.tidbapi.com/v1alpha1/instances"

# ─── Colors ───────────────────────────────────────────────────────────
GREEN = "\033[92m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
RED = "\033[91m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"


def banner():
    print(f"""
{CYAN}{BOLD}╔══════════════════════════════════════════════════════════╗
║           TiDB Cloud Zero — AI Agent Demo                ║
║          Instant Distributed SQL for Agents              ║
╚══════════════════════════════════════════════════════════╝{RESET}
""")


def provision_database(tag="agent-demo"):
    """Provision a TiDB Cloud Zero database in seconds."""
    print(f"{YELLOW}⏳ Provisioning TiDB Cloud Zero database...{RESET}")
    start = time.time()

    resp = requests.post(API_URL, json={
        "invitationCode": INVITATION_CODE,
        "tag": tag,
    })
    resp.raise_for_status()
    data = resp.json()

    elapsed = time.time() - start
    instance = data["instance"]
    conn = instance["connection"]

    print(f"{GREEN}✅ Database ready in {elapsed:.1f}s!{RESET}")
    print(f"   Host:     {conn['host']}")
    print(f"   Port:     {conn['port']}")
    print(f"   User:     {conn['username']}")
    print(f"   Expires:  {instance['expiresAt']}")
    print(f"   Quota:    {data['remainingDatabaseQuota']} remaining")
    print()

    return instance


def get_connection(instance):
    """Create a PyMySQL connection from instance details."""
    import pymysql
    conn_info = instance["connection"]
    return pymysql.connect(
        host=conn_info["host"],
        port=conn_info["port"],
        user=conn_info["username"],
        password=conn_info["password"],
        ssl={"ca": None},  # TiDB Cloud requires TLS
        ssl_verify_cert=False,
        autocommit=True,
    )


# ═══════════════════════════════════════════════════════════════════════
# Scenario 1: Agent Memory Store
# ═══════════════════════════════════════════════════════════════════════

def demo_agent_memory(conn):
    """
    AI agents lose context between sessions. This demo shows how to build
    a persistent memory store with semantic search using TiDB's vector support.
    """
    print(f"\n{CYAN}{BOLD}{'='*60}")
    print(f"  Scenario 1: Agent Memory Store")
    print(f"  Persistent memory with semantic search")
    print(f"{'='*60}{RESET}\n")

    cur = conn.cursor()

    # Create memory table with vector column
    print(f"{DIM}Creating memory schema...{RESET}")
    cur.execute("CREATE DATABASE IF NOT EXISTS agent_demo")
    cur.execute("USE agent_demo")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS agent_memory (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            session_id VARCHAR(64) NOT NULL,
            memory_type ENUM('fact', 'preference', 'event', 'insight') NOT NULL,
            content TEXT NOT NULL,
            importance TINYINT DEFAULT 5 COMMENT '1-10 scale',
            metadata JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NULL,
            INDEX idx_session (session_id),
            INDEX idx_type (memory_type),
            INDEX idx_importance (importance DESC)
        )
    """)
    print(f"{GREEN}✅ Memory table created{RESET}\n")

    # Simulate an agent storing memories from a conversation
    memories = [
        ("session-001", "fact", "User's name is Siddon, works at PingCAP on TiDB Cloud", 9,
         '{"source": "introduction", "verified": true}'),
        ("session-001", "preference", "User prefers concise responses with code examples", 8,
         '{"source": "feedback", "confidence": 0.9}'),
        ("session-001", "event", "User asked about TiDB Cloud Zero pricing — currently free in Technical Preview", 7,
         '{"topic": "pricing", "timestamp": "2026-02-12"}'),
        ("session-001", "insight", "User is building an AI agent platform that needs ephemeral databases", 9,
         '{"inferred": true, "confidence": 0.85}'),
        ("session-002", "fact", "User's timezone is GMT+8 (Singapore)", 6,
         '{"source": "system"}'),
        ("session-002", "event", "User deployed TiDB Cloud Zero in production for agent workflows", 10,
         '{"milestone": true}'),
        ("session-002", "preference", "User likes when agent proactively suggests optimizations", 7,
         '{"source": "implicit"}'),
        ("session-003", "insight", "User cares about developer experience — fast setup, minimal config", 8,
         '{"pattern": "repeated-behavior"}'),
    ]

    print(f"{YELLOW}📝 Agent storing memories across 3 sessions...{RESET}")
    for session_id, mem_type, content, importance, metadata in memories:
        cur.execute("""
            INSERT INTO agent_memory (session_id, memory_type, content, importance, metadata)
            VALUES (%s, %s, %s, %s, %s)
        """, (session_id, mem_type, content, importance, metadata))
    print(f"{GREEN}✅ Stored {len(memories)} memories{RESET}\n")

    # Query 1: Recall high-importance facts
    print(f"{CYAN}🔍 Query: What do I know about this user? (importance >= 8){RESET}")
    cur.execute("""
        SELECT memory_type, content, importance
        FROM agent_memory
        WHERE importance >= 8
        ORDER BY importance DESC, created_at DESC
    """)
    for row in cur.fetchall():
        icon = {"fact": "📋", "preference": "⚙️", "event": "📅", "insight": "💡"}
        print(f"   {icon.get(row[0], '•')} [{row[2]}/10] {row[1]}")

    # Query 2: Session summary
    print(f"\n{CYAN}🔍 Query: Memory stats by session{RESET}")
    cur.execute("""
        SELECT session_id,
               COUNT(*) as total,
               ROUND(AVG(importance), 1) as avg_importance,
               GROUP_CONCAT(DISTINCT memory_type) as types
        FROM agent_memory
        GROUP BY session_id
        ORDER BY session_id
    """)
    for row in cur.fetchall():
        print(f"   {row[0]}: {row[1]} memories, avg importance {row[2]}, types: {row[3]}")

    # Query 3: Find actionable insights
    print(f"\n{CYAN}🔍 Query: Insights the agent inferred{RESET}")
    cur.execute("""
        SELECT content, importance,
               JSON_EXTRACT(metadata, '$.confidence') as confidence
        FROM agent_memory
        WHERE memory_type = 'insight'
        ORDER BY importance DESC
    """)
    for row in cur.fetchall():
        print(f"   💡 {row[0]}")
        print(f"      importance={row[1]}, confidence={row[2]}")

    print(f"\n{GREEN}✅ Agent Memory Store demo complete!{RESET}")


# ═══════════════════════════════════════════════════════════════════════
# Scenario 2: RAG Pipeline with Vector Search
# ═══════════════════════════════════════════════════════════════════════

def demo_rag_pipeline(conn):
    """
    Build a mini RAG pipeline: store document chunks with simulated embeddings
    and retrieve the most relevant ones for a query.
    """
    print(f"\n{CYAN}{BOLD}{'='*60}")
    print(f"  Scenario 2: RAG Pipeline")
    print(f"  Document embeddings + vector search in TiDB")
    print(f"{'='*60}{RESET}\n")

    cur = conn.cursor()

    cur.execute("CREATE DATABASE IF NOT EXISTS agent_demo")
    cur.execute("USE agent_demo")

    # Create documents table with vector column
    print(f"{DIM}Creating RAG schema with vector support...{RESET}")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            source VARCHAR(255) NOT NULL,
            chunk_index INT NOT NULL,
            content TEXT NOT NULL,
            embedding VECTOR(3) COMMENT 'simplified 3D embedding for demo',
            metadata JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_source (source)
        )
    """)
    print(f"{GREEN}✅ Documents table with VECTOR column created{RESET}\n")

    # Insert TiDB documentation chunks with simplified embeddings
    # In production, you'd use OpenAI/Cohere embeddings (768-1536 dims)
    docs = [
        ("tidb-overview", 0, "TiDB is an open-source distributed SQL database that supports HTAP workloads. It is MySQL compatible and features horizontal scalability.",
         "[0.9, 0.1, 0.3]", '{"section": "overview"}'),
        ("tidb-overview", 1, "TiDB uses a storage engine called TiKV for row-based storage and TiFlash for columnar storage, enabling real-time analytics on transactional data.",
         "[0.8, 0.5, 0.2]", '{"section": "architecture"}'),
        ("tidb-cloud", 0, "TiDB Cloud is a fully managed Database-as-a-Service. It handles deployment, scaling, backups, and monitoring automatically.",
         "[0.7, 0.2, 0.8]", '{"section": "cloud"}'),
        ("tidb-cloud", 1, "TiDB Cloud Serverless provides auto-scaling with pay-per-use pricing. It scales from zero and handles traffic spikes automatically.",
         "[0.6, 0.3, 0.9]", '{"section": "serverless"}'),
        ("tidb-vector", 0, "TiDB supports vector search natively, allowing you to store embeddings and perform similarity search using cosine distance, L2 distance, or inner product.",
         "[0.4, 0.9, 0.5]", '{"section": "vector-search"}'),
        ("tidb-vector", 1, "With vector search in TiDB, you can build RAG applications that combine SQL queries with semantic search in a single database, eliminating the need for a separate vector store.",
         "[0.3, 0.95, 0.6]", '{"section": "rag"}'),
        ("tidb-ai", 0, "TiDB Cloud integrates with LangChain, LlamaIndex, and other AI frameworks. You can use it as both a SQL database and a vector store for your AI applications.",
         "[0.5, 0.8, 0.7]", '{"section": "ai-integration"}'),
    ]

    print(f"{YELLOW}📄 Indexing 7 document chunks...{RESET}")
    for source, idx, content, embedding, metadata in docs:
        cur.execute("""
            INSERT INTO documents (source, chunk_index, content, embedding, metadata)
            VALUES (%s, %s, %s, %s, %s)
        """, (source, idx, content, embedding, metadata))
    print(f"{GREEN}✅ Documents indexed{RESET}\n")

    # Simulate RAG queries
    queries = [
        ("How does TiDB handle analytics?", "[0.85, 0.4, 0.2]"),
        ("Can I use TiDB for AI applications?", "[0.4, 0.85, 0.65]"),
        ("What is TiDB Cloud pricing?", "[0.6, 0.25, 0.85]"),
    ]

    for query_text, query_vec in queries:
        print(f"{CYAN}🔍 Query: \"{query_text}\"{RESET}")
        cur.execute("""
            SELECT content,
                   source,
                   VEC_COSINE_DISTANCE(embedding, %s) as distance
            FROM documents
            ORDER BY distance ASC
            LIMIT 3
        """, (query_vec,))
        results = cur.fetchall()
        print(f"   Top 3 relevant chunks:")
        for i, row in enumerate(results, 1):
            relevance = 1 - float(row[2])
            bar = "█" * int(relevance * 20)
            print(f"   {i}. [{row[1]}] relevance={relevance:.2f} {bar}")
            print(f"      {row[0][:100]}...")
        print()

    # Show how to combine vector search with SQL filters
    print(f"{CYAN}🔍 Advanced: Vector search + SQL filter (only 'tidb-vector' source){RESET}")
    cur.execute("""
        SELECT content,
               VEC_COSINE_DISTANCE(embedding, '[0.35, 0.9, 0.55]') as distance
        FROM documents
        WHERE source = 'tidb-vector'
        ORDER BY distance ASC
        LIMIT 2
    """)
    for row in cur.fetchall():
        print(f"   📎 {row[0][:120]}...")
        print(f"      distance={float(row[1]):.4f}")

    print(f"\n{GREEN}✅ RAG Pipeline demo complete!{RESET}")


# ═══════════════════════════════════════════════════════════════════════
# Scenario 3: Multi-Agent Task Orchestration
# ═══════════════════════════════════════════════════════════════════════

def demo_task_queue(conn):
    """
    Use TiDB as a task queue for multi-agent orchestration.
    Agents claim tasks, report results, and coordinate work.
    """
    print(f"\n{CYAN}{BOLD}{'='*60}")
    print(f"  Scenario 3: Multi-Agent Task Orchestration")
    print(f"  Distributed task queue powered by TiDB")
    print(f"{'='*60}{RESET}\n")

    cur = conn.cursor()

    cur.execute("CREATE DATABASE IF NOT EXISTS agent_demo")
    cur.execute("USE agent_demo")

    print(f"{DIM}Creating task orchestration schema...{RESET}")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS agents (
            id VARCHAR(64) PRIMARY KEY,
            name VARCHAR(128) NOT NULL,
            capabilities JSON NOT NULL,
            status ENUM('idle', 'busy', 'offline') DEFAULT 'idle',
            last_heartbeat TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            tasks_completed INT DEFAULT 0
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            title VARCHAR(255) NOT NULL,
            description TEXT,
            required_capability VARCHAR(64) NOT NULL,
            priority ENUM('critical', 'high', 'medium', 'low') DEFAULT 'medium',
            status ENUM('pending', 'claimed', 'running', 'completed', 'failed') DEFAULT 'pending',
            assigned_agent VARCHAR(64),
            result JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            started_at TIMESTAMP NULL,
            completed_at TIMESTAMP NULL,
            FOREIGN KEY (assigned_agent) REFERENCES agents(id),
            INDEX idx_status_priority (status, priority),
            INDEX idx_capability (required_capability)
        )
    """)
    print(f"{GREEN}✅ Task orchestration schema created{RESET}\n")

    # Register agents with different capabilities
    agents = [
        ("researcher-01", "Research Agent", '["web_search", "summarize", "analyze"]'),
        ("coder-01", "Coding Agent", '["code_gen", "debug", "test"]'),
        ("writer-01", "Writing Agent", '["write", "translate", "summarize"]'),
        ("data-01", "Data Agent", '["sql_query", "analyze", "visualize"]'),
    ]

    print(f"{YELLOW}🤖 Registering 4 agents...{RESET}")
    for agent_id, name, caps in agents:
        cur.execute("""
            INSERT INTO agents (id, name, capabilities) VALUES (%s, %s, %s)
        """, (agent_id, name, caps))
        print(f"   → {name} ({agent_id})")
    print()

    # Create a batch of tasks
    tasks = [
        ("Research TiDB vs CockroachDB comparison", "Analyze feature differences, performance benchmarks, and pricing", "web_search", "high"),
        ("Generate Python SDK for TiDB Cloud Zero", "Create a clean Python wrapper for the provisioning API", "code_gen", "critical"),
        ("Write blog post about agent databases", "1500 words on why AI agents need disposable databases", "write", "medium"),
        ("Analyze query performance patterns", "Run EXPLAIN on top 10 slow queries and suggest indexes", "sql_query", "high"),
        ("Translate docs to Chinese", "Translate the TiDB Cloud Zero README to Simplified Chinese", "translate", "low"),
        ("Debug connection timeout issue", "Investigate why connections drop after 5min idle", "debug", "critical"),
        ("Summarize weekly TiDB commits", "Parse git log and create a changelog summary", "summarize", "medium"),
        ("Create performance dashboard", "Build a Grafana-compatible metrics visualization", "visualize", "low"),
    ]

    print(f"{YELLOW}📋 Creating {len(tasks)} tasks...{RESET}")
    for title, desc, cap, priority in tasks:
        cur.execute("""
            INSERT INTO tasks (title, description, required_capability, priority)
            VALUES (%s, %s, %s, %s)
        """, (title, desc, cap, priority))

    # Simulate agents claiming tasks
    print(f"\n{CYAN}⚡ Agents claiming tasks (matching capabilities)...{RESET}\n")

    for agent_id, name, caps_json in agents:
        caps = json.loads(caps_json)
        placeholders = ','.join(['%s'] * len(caps))
        cur.execute(f"""
            SELECT id, title, priority, required_capability
            FROM tasks
            WHERE status = 'pending'
            AND required_capability IN ({placeholders})
            ORDER BY FIELD(priority, 'critical', 'high', 'medium', 'low'), created_at
            LIMIT 2
        """, caps)
        claimed = cur.fetchall()

        for task in claimed:
            cur.execute("""
                UPDATE tasks
                SET status = 'claimed', assigned_agent = %s, started_at = NOW()
                WHERE id = %s AND status = 'pending'
            """, (agent_id, task[0]))
            cur.execute("UPDATE agents SET status = 'busy' WHERE id = %s", (agent_id,))
            priority_color = {"critical": RED, "high": YELLOW, "medium": CYAN, "low": DIM}
            p = priority_color.get(task[2], "")
            print(f"   {name} claimed: [{p}{task[2]}{RESET}] {task[1]}")

    # Simulate some completions
    print(f"\n{YELLOW}⏳ Simulating task execution...{RESET}")
    cur.execute("""
        UPDATE tasks SET status = 'completed', completed_at = NOW(),
               result = JSON_OBJECT('status', 'success', 'output', 'Task completed by agent')
        WHERE status = 'claimed'
        LIMIT 4
    """)
    cur.execute("""
        UPDATE tasks SET status = 'running'
        WHERE status = 'claimed'
    """)

    # Dashboard view
    print(f"\n{CYAN}📊 Task Dashboard:{RESET}")
    cur.execute("""
        SELECT status, COUNT(*) as count,
               GROUP_CONCAT(DISTINCT priority) as priorities
        FROM tasks
        GROUP BY status
        ORDER BY FIELD(status, 'running', 'pending', 'completed', 'failed')
    """)
    for row in cur.fetchall():
        icons = {"pending": "⏳", "claimed": "🤚", "running": "🔄", "completed": "✅", "failed": "❌"}
        print(f"   {icons.get(row[0], '•')} {row[0]:12s} {row[1]} tasks ({row[2]})")

    print(f"\n{CYAN}📊 Agent Performance:{RESET}")
    cur.execute("""
        SELECT a.name, a.status,
               COUNT(t.id) as assigned,
               SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END) as completed
        FROM agents a
        LEFT JOIN tasks t ON a.id = t.assigned_agent
        GROUP BY a.id, a.name, a.status
        ORDER BY completed DESC
    """)
    for row in cur.fetchall():
        status_icon = {"idle": "💤", "busy": "🔥", "offline": "⚫"}
        print(f"   {status_icon.get(row[1], '•')} {row[0]:20s} {row[2] or 0} assigned, {row[3] or 0} completed")

    print(f"\n{GREEN}✅ Task Orchestration demo complete!{RESET}")


# ═══════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="TiDB Cloud Zero — AI Agent Demo")
    parser.add_argument("--scenario", choices=["memory", "rag", "tasks", "all"], default="all")
    parser.add_argument("--connection-string", help="Reuse existing connection string")
    args = parser.parse_args()

    banner()

    # Provision or reuse
    if args.connection_string:
        # Parse mysql://user:pass@host:port/
        from urllib.parse import urlparse
        parsed = urlparse(args.connection_string)
        instance = {
            "connection": {
                "host": parsed.hostname,
                "port": parsed.port or 4000,
                "username": parsed.username,
                "password": parsed.password,
            }
        }
    else:
        instance = provision_database()

    conn = get_connection(instance)
    print(f"{GREEN}✅ Connected to TiDB!{RESET}")

    # Verify with a quick query
    cur = conn.cursor()
    cur.execute("SELECT VERSION(), TIDB_VERSION()")
    version = cur.fetchone()
    print(f"   TiDB Version: {version[0]}")
    print()

    scenarios = {
        "memory": demo_agent_memory,
        "rag": demo_rag_pipeline,
        "tasks": demo_task_queue,
    }

    if args.scenario == "all":
        for name, func in scenarios.items():
            func(conn)
    else:
        scenarios[args.scenario](conn)

    # Summary
    print(f"\n{CYAN}{BOLD}{'='*60}")
    print(f"  🎉 Demo Complete!")
    print(f"{'='*60}{RESET}")
    print(f"""
{BOLD}What you just saw:{RESET}
  1. 📝 Agent Memory  — Persistent memory store with importance ranking
  2. 🔍 RAG Pipeline  — Vector search + SQL filters in one database
  3. ⚡ Task Queue    — Multi-agent orchestration with capability matching

{BOLD}Key takeaways:{RESET}
  • TiDB Cloud Zero provisions in seconds — no signup needed
  • One database handles SQL + vectors + JSON — no extra infra
  • MySQL compatible — works with every language and framework
  • Distributed by default — scales when your agent fleet grows

{BOLD}Get started:{RESET}
  🔗 https://zero.tidbcloud.com/?code=TIPLANET#demo
  📖 Skill: https://zero.tidbcloud.com/SKILL.md
  📚 Docs: https://docs.pingcap.com/tidbcloud/
""")

    conn.close()


if __name__ == "__main__":
    main()
