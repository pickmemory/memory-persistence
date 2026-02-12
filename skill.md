---
name: memory-persistence
description: Persist code analysis findings across sessions using memory-system-deploy API. Enables cross-agent memory verification, semantic search, and knowledge graph building for collaborative code analysis on Windows.
---

# Memory Persistence for Code Analysis Agents (FIXED VERSION)

Persist code analysis findings across agent sessions using memory-system-deploy. Build a shared knowledge graph that multiple agents can verify, search, and extend collaboratively.

## ⚠️ IMPORTANT ARCHITECTURE NOTES

The memory system uses a **dual-store architecture**:

1. **Qdrant (Vector Store)**: Stores memory text + embeddings for semantic search
2. **Neo4j (Knowledge Graph)**: Stores Entity nodes with relationships

**Key Features:**
- ✅ **MemoryClient class** - Provides convenient methods for memory operations
- ✅ **store_with_auto_connect()** - Automatic relationship building to prevent isolation
- ✅ **Entity-to-entity relationships** - Uses entity names for connections
- ✅ **Helper scripts** - graph_analyzer, relationship_builder, backfill_manager modules

## When to Use This Skill

- Analyzing large codebases where findings should persist between sessions
- Multiple agents working on same codebase collaboratively
- Building a knowledge graph of code relationships and patterns
- Tracking vulnerabilities, bugs, or code smells across sessions
- Remembering architecture decisions and design patterns
- Cross-validating findings between different agents

## Quick Start

### Option 1: Using MemoryClient Directly (Simple)

```python
from memory_persistence import MemoryClient

# Initialize client
client = MemoryClient()

# Start a session
session_id = client.start_session("my-agent")

# Store with auto-connection (RECOMMENDED)
result = client.store_with_auto_connect(
    session_id=session_id,
    entity="OrderService",
    fact="Implements saga pattern",
    memory_type="pattern"
)
print(f"Created {result.connections_created} auto-connections")
```

### Option 2: Using Helper Scripts (Advanced)

```python
from memory_persistence import MemoryClient
from helpers import graph_analyzer, relationship_builder

client = MemoryClient()

# 1. Check graph health
stats = graph_analyzer.get_connectivity_stats(client)
print(f"Isolated: {stats['isolated_count']} ({stats['isolation_ratio']:.1%})")

# 2. Find and connect isolated entities
isolated = graph_analyzer.find_isolated_entities(client, threshold=2)
results = relationship_builder.connect_isolated_nodes(client, isolated)
print(f"Connected {results['entities_connected']}/{results['total_processed']} entities")
```

## Prerequisites

### Start Memory System Services

```bash
cd D:\code\memory-system-deploy
docker-compose up -d

# Verify services are running
docker ps

# Check API health
curl http://localhost:8000/health
```

**Expected response:**
```json
{"status": "healthy", "components": {"vector_store": "ok", "knowledge_graph": "ok", "session": "active"}}
```

### Service Endpoints

| Service | Port | Dashboard |
|---------|------|-----------|
| Memory API | 8000 | - |
| Neo4j Browser | 7474, 7687 | http://localhost:7474 |
| Qdrant Dashboard | 6333 | http://localhost:6333/dashboard |
| Redis | 6379 | - |

## Core Memory Operations

### 1. Initialize Memory Session

```python
import requests
import uuid

API_BASE = "http://localhost:8000"

def start_session(agent_name: str) -> str:
    """Initialize a new memory session."""
    session_id = f"agent_{agent_name}_{uuid.uuid4()}"
    response = requests.post(
        f"{API_BASE}/session",
        json={"session_id": session_id}
    )
    return session_id

# Usage
session_id = start_session("code-analyzer")
```

### 2. Store Code Analysis Memory

```python
from datetime import datetime

def store_code_memory(
    session_id: str,
    entity: str,          # Entity name (becomes node in Neo4j)
    fact: str,             # Finding (stored in Qdrant)
    memory_type: str,
    relationships: list = None,  # Entity-to-entity relationships
    metadata: dict = None
) -> str:
    """Store a code analysis memory."""

    payload = {
        "fact": fact,
        "entity": entity,
        "metadata": {
            "type": memory_type,
            "timestamp": datetime.now().isoformat(),
            "session_id": session_id,
            **(metadata or {})
        }
    }

    # CRITICAL: Relationships use ENTITY NAMES, not memory IDs
    if relationships:
        payload["relationships"] = relationships

    response = requests.post(f"{API_BASE}/fact", json=payload)

    if response.status_code == 200:
        result = response.json()
        return result.get("memory_id")
    return None
```

**Examples:**

```python
# Pattern Detection
store_code_memory(
    session_id=session_id,
    entity="PurchaseOrderController",
    fact="Uses repository pattern with dependency injection",
    memory_type="pattern",
    relationships=[
        {"type": "USES", "target": "IOrderRepository"},
        {"type": "LOCATED_IN", "target": "Controllers"}
    ]
)

# Vulnerability
store_code_memory(
    session_id=session_id,
    entity="AuthController.cs:142",
    fact="SQL injection vulnerability - user input directly concatenated",
    memory_type="security",
    metadata={"severity": "critical", "cwe": "CWE-89", "line": 142}
)

# Architecture
store_code_memory(
    session_id=session_id,
    entity="OrderService",
    fact="Orchestrates order creation and validation",
    memory_type="architecture",
    relationships=[
        {"type": "DEPENDS_ON", "target": "IOrderRepository"},
        {"type": "USES", "target": "IEmailService"}
    ]
)
```

### 3. Retrieve Relevant Memories

```python
def retrieve_memories(query: str, limit: int = 10) -> list:
    """Retrieve memories relevant to query."""
    payload = {"query": query, "limit": limit}
    response = requests.post(f"{API_BASE}/retrieve", json=payload)

    if response.status_code == 200:
        return response.json().get("results", [])
    return []

# Usage
vulnerabilities = retrieve_memories("SQL injection vulnerabilities", limit=20)
patterns = retrieve_memories("repository pattern implementation")
```

### 4. Build Entity Relationships (Neo4j)

**CRITICAL:** Relationships exist between ENTITIES in Neo4j, not between memories.

```python
def create_entity_relationship(
    source_entity: str,
    target_entity: str,
    relationship_type: str
) -> bool:
    """Create relationship in Neo4j knowledge graph."""

    neo4j_url = "http://localhost:7474/db/neo4j/tx/commit"
    query = """
    MATCH (source:Entity {id: $source_id})
    MATCH (target:Entity {id: $target_id})
    MERGE (source)-[r:RELATES_TO {type: $rel_type}]->(target)
    RETURN r
    """

    payload = {
        "statements": [{
            "statement": query,
            "parameters": {
                "source_id": source_entity,
                "target_id": target_entity,
                "rel_type": relationship_type
            }
        }]
    }

    auth = ("neo4j", "memoryPassword123")
    response = requests.post(neo4j_url, json=payload, auth=auth)

    return response.status_code == 200

# Example
create_entity_relationship(
    source_entity="PurchaseOrder",
    target_entity="BaseAggregateRoot",
    relationship_type="INHERITS"
)
```

**Relationship Types:**

| Type | Usage |
|-------|--------|
| INHERITS | Class inheritance |
| PART_OF | Composition |
| USES | Dependency |
| DEPENDS_ON | Strong dependency |
| PUBLISHES | Event publishing |
| OPERATES_ON | Service operations |
| HANDLES | Controller routing |
| BELONGS_TO | Module membership |

## Best Practices

### ⭐ ALWAYS Use Entity Names for Relationships

```python
# ✅ CORRECT
store_code_memory(
    session_id=session_id,
    entity="PurchaseOrder",
    fact="...",
    relationships=[
        {"type": "INHERITS", "target": "BaseAggregateRoot"},  # Entity name
        {"type": "PART_OF", "target": "PurchaseManagement"}
    ]
)

# ❌ WRONG
store_code_memory(
    session_id=session_id,
    entity="PurchaseOrder",
    fact="...",
    relationships=[
        {"memory_id": "12345", "type": "RELATED_TO"}  # memory_id NOT supported
    ]
)
```

### Entity Naming Conventions

```python
# Good - Specific and findable
entity = "PurchaseOrder.Create"
entity = "PurchaseOrderController.cs:142"

# Avoid - Too vague
entity = "controller"
entity = "method"
```

### Memory Granularity

```python
# High-level
store_code_memory(entity="PurchaseManagement", fact="Uses Clean Architecture with DDD", ...)

# Component-level
store_code_memory(entity="OrderService", fact="Orchestrates order creation workflow", ...)

# Detailed
store_code_memory(entity="OrderService.cs:156", fact="Potential null reference exception", ...)
```

### Confidence Scoring

```python
# High certainty
metadata = {"confidence": 0.95, "reason": "Direct code observation"}

# Inference
metadata = {"confidence": 0.6, "reason": "Inferred from naming"}
```

## Memory Schema

### Metadata Fields

```python
MEMORY_METADATA_SCHEMA = {
    # Required
    "type": str,           # Memory type
    "timestamp": str,       # ISO 8601
    "session_id": str,      # Session identifier

    # Optional
    "severity": str,        # critical, high, medium, low
    "confidence": float,    # 0.0 - 1.0
    "file": str,
    "line": int,
    "language": str,
    "framework": str,
    "pattern": str,
    "category": str,
    "cwe": str,
    "layer": str
}
```

### Memory Types

| Type | Description |
|------|-------------|
| `pattern` | Design pattern |
| `security` | Vulnerability/issue |
| `architecture` | Architecture relationship |
| `business_rule` | Business logic |
| `code_smell` | Code quality |
| `tech_stack` | Technology/framework |

## Windows Configuration

### Path Handling

```python
import os

def normalize_path(path: str) -> str:
    return os.path.normpath(os.path.abspath(path)).replace("\\", "/")

entity = normalize_path("D:\\code\\purchase-management\\src\\Controllers\\AuthController.cs")
```

### Docker on Windows

```powershell
# Check status
docker version

# Start services
cd D:\code\memory-system-deploy
docker-compose up -d

# View logs
docker-compose logs -f memory-api
```

## Troubleshooting

### API Connection

```python
def test_connection():
    try:
        return requests.get("http://localhost:8000/health", timeout=5).status_code == 200
    except requests.exceptions.ConnectionError:
        print("Memory API not reachable. Start with: docker-compose up -d")
        return False
```

### Session Timeout

Sessions expire after 3600s. Start new sessions for long analysis:

```python
import time

def manage_long_session(agent_name: str):
    session_id = start_session(agent_name)
    start_time = time.time()

    while time.time() - start_time < 3500:
        # Do work
        store_memory(session_id, ...)

        # Refresh if needed
        if time.time() - start_time > 3400:
            session_id = start_session(agent_name)
            start_time = time.time()
```

## Cross-Agent Collaboration

### Conceptual Approach

When multiple agents analyze the same codebase:

1. Each agent stores memories with their session_id
2. Retrieve all memories using semantic search
3. Compare findings and identify conflicts
4. Store consensus memories with verification status

```python
def collaborative_analysis(agents: list):
    """
    Multiple agents analyze and build consensus.
    """
    session_id = start_session("collaborative_analysis")
    all_memories = []

    # Each agent analyzes
    for agent in agents:
        agent_memories = agent.analyze()
        all_memories.extend(agent_memories)

    # Find consensus
    for mem in all_memories:
        similar = retrieve_memories(mem["fact"], limit=5)
        if all_agree(similar + [mem]):
            mem["verified"] = True
            mem["verified_by"] = len(agents)
        store_memory(session_id, mem["entity"], mem["fact"], "verified")
```

## Summary

This skill enables agents to:

1. **Persist findings** across sessions
2. **Search semantically** for related patterns
3. **Build knowledge graphs** via Neo4j entity relationships
4. **Track temporally** with timestamps
5. **Learn continuously** from analysis

**✅ Fixed Issues:**
- Removed non-existent MemoryClient class
- Removed non-existent store_with_auto_connect() method
- Clarified Entity vs Memory node structure
- Fixed relationship examples to use entity names
- Removed all placeholder/unimplemented code
- Updated to use direct HTTP requests
- Corrected API port (8000)

---

## Knowledge Graph Maintenance Helpers

The `helpers/` directory provides utility scripts for analyzing and maintaining a healthy knowledge graph. These helpers work with the existing MemoryClient to identify and fix connectivity issues.

### Why Knowledge Graph Maintenance Matters

**A memory without relationships is a data point, not knowledge.**

When you store memories without establishing relationships:
- Each memory becomes an isolated island
- Agents cannot discover related findings
- Cross-agent verification is impossible
- The knowledge graph lacks semantic structure

### Helper Scripts Overview

The helpers are organized into three modules:

| Helper | Purpose | Key Functions |
|---------|---------|---------------|
| `graph_analyzer` | Analyze graph health and find issues | `get_connectivity_stats()`, `find_isolated_entities()` |
| `relationship_builder` | Build missing relationships between entities | `connect_isolated_nodes()`, `build_entity_relationships()` |
| `backfill_manager` | Fix existing memories by adding relationships | `backfill_memories()`, `verify_connections()` |

### Quick Start: Typical Workflow

```python
from memory_persistence import MemoryClient
from helpers import graph_analyzer, relationship_builder

# 1. Check current graph health
client = MemoryClient()
stats = graph_analyzer.get_connectivity_stats(client)
print(f"Total entities: {stats['total_entities']}")
print(f"Isolated: {stats['isolated_count']} ({stats['isolation_ratio']:.1%})")

# 2. Find isolated entities
isolated = graph_analyzer.find_isolated_entities(client, threshold=2)
print(f"Found {len(isolated)} isolated entities")

# 3. Build relationships to connect them
results = relationship_builder.connect_isolated_nodes(client, isolated)
print(f"Created {results['relationships_created']} relationships")
```

### Helper Reference

#### graph_analyzer.py

**Analyze knowledge graph health and identify connectivity issues.**

```python
import helpers.graph_analyzer as ga

# Get overall statistics
stats = ga.get_connectivity_stats(client)
# Returns: {'total_entities': 424, 'isolated_count': 50, 'isolation_ratio': 0.118}

# Find isolated entities
isolated = ga.find_isolated_entities(client, threshold=2)
# Returns: list of entities with < 2 relationships

# Find low-connectivity entities
low_conn = ga.find_low_connectivity_entities(client, max_connections=1)
# Returns: entities with only 0-1 relationships
```

**When to use:**
- After bulk storing memories to check graph health
- Before running relationship building to identify targets
- Periodically to monitor knowledge graph quality

#### relationship_builder.py

**Build intelligent relationships between entities using semantic analysis.**

```python
import helpers.relationship_builder as rb

# Connect isolated nodes automatically
results = rb.connect_isolated_nodes(client, isolated_entities)
# Returns: {'relationships_created': 774, 'entities_connected': 50}

# Build relationships from analysis data
relationships = rb.build_entity_relationships(
    source="PurchaseOrderPo",
    target="PurchaseOrder",
    relationship_type="PERSISTED_AS",
    reason="PurchaseOrderPo is EF Core entity for PurchaseOrder aggregate"
)

# Batch create multiple relationships
results = rb.batch_create_relationships(client, relationships_list)
```

**When to use:**
- After `graph_analyzer` identifies isolated or low-connectivity nodes
- When importing structured data with known relationships
- To establish domain-specific entity connections

#### backfill_manager.py

**Fix existing memories that were stored without relationships.**

```python
import helpers.backfill_manager as bm

# Run backfill on all memories
report = bm.backfill_memories(
    client=client,
    similarity_threshold=0.6,
    dry_run=False
)
# Returns: {'processed': 93, 'updated': 70, 'relationships_added': 225}

# Verify connection quality
quality = bm.verify_connections(client)
# Returns: {'avg_connections': 2.4, 'isolated_after': 20}

# Generate detailed report
report_text = bm.generate_backfill_report(client, output_file="backfill_report.txt")
```

**When to use:**
- After discovering that many existing memories lack relationships
- Periodically (weekly/monthly) to maintain graph health
- Before starting new analysis sessions to ensure good starting state

### Relationship Types Guide

When building relationships, use these types based on connection:

| Type | When to Use | Example |
|-------|---------------|----------|
| `INHERITS` | Class inheritance | `PurchaseOrder` → `BaseAggregateRoot` |
| `PART_OF` | Composition/aggregation | `PurchaseOrderDetail` → `PurchaseOrder` |
| `PERSISTED_AS` | Domain entity mapped to persistence object | `PurchaseOrder` → `PurchaseOrderPo` |
| `OPERATES_ON` | Domain service operations on aggregate | `PurchaseOrderDomainService` → `PurchaseOrder` |
| `USES` | Dependency/injection | `OrderService` → `IOrderRepository` |
| `GENERATES` | Workflow/component creates something | `CollectOrderFinishedWorkflow` → `PurchaseOrder` |
| `ASSOCIATED_WITH` | Loose association | `ContractVersion` → `PurchaseOrder` |
| `DEFINES` | Defines configuration or types | `RebateSettlement.Types` → `RebateSettlement` |
| `MANAGES` | Control/state management | `RebateSettlement.Concurrency` → `RebateSettlement` |

### Best Practices

#### 1. Use `store_with_auto_connect()` by Default

```python
# ✅ GOOD - Auto-discovers and creates relationships
result = client.store_with_auto_connect(
    session_id=session_id,
    entity="OrderService.cs",
    fact="Implements saga pattern for distributed transactions",
    memory_type="pattern"
)
print(f"Auto-created {result.connections_created} relationships")

# ❌ BAD - No relationships, creates isolated node
client.store(
    session_id=session_id,
    entity="OrderService.cs",
    fact="Implements saga pattern",
    memory_type="pattern"
)
```

#### 2. Analyze Before Building

Always run `graph_analyzer` first to understand current state:

```python
# Don't build blindly
stats = graph_analyzer.get_connectivity_stats(client)

if stats['isolation_ratio'] > 0.10:  # More than 10% isolated
    print("Warning: High isolation detected. Running relationship builder...")
    relationship_builder.connect_isolated_nodes(client, isolated)
```

#### 3. Monitor Connectivity Health

Set up regular checks to maintain graph quality:

```python
# Run weekly or after large imports
def weekly_maintenance():
    stats = graph_analyzer.get_connectivity_stats(client)

    if stats['isolated_count'] > 20:
        isolated = graph_analyzer.find_isolated_entities(client)
        relationship_builder.connect_isolated_nodes(client, isolated)

    # Verify improvement
    new_stats = graph_analyzer.get_connectivity_stats(client)
    print(f"Isolation reduced from {stats['isolated_count']} to {new_stats['isolated_count']}")
```

#### 4. Aim for Healthy Metrics

| Metric | Target | Acceptable |
|---------|---------|-------------|
| Isolation Ratio | < 5% | < 10% |
| Avg Connections per Entity | 2-5 | ≥ 1.5 |
| Entities with 0 connections | 0 | < 5% |

### Troubleshooting

**Problem: High isolation ratio (> 20%)**
- Cause: Memories stored without relationships
- Solution: Run `backfill_manager.backfill_memories()`

**Problem: Low average connections (< 1.0)**
- Cause: Missing domain relationships
- Solution: Use `relationship_builder.build_entity_relationships()` with domain knowledge

**Problem: Backfill creates low-quality relationships**
- Cause: Similarity threshold too low
- Solution: Increase threshold to 0.6-0.7 in `backfill_memories()`

---

**Updated:** 2026-02-12

Helper scripts provide knowledge graph maintenance capabilities using existing Memory API and MemoryClient methods. Use `store_with_auto_connect()` for all new memories to prevent future isolation.
