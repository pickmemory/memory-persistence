---
name: memory-persistence
description: Persist code analysis findings across sessions using memory-system-deploy API. Enables cross-agent memory verification, semantic search, and knowledge graph building for collaborative code analysis on Windows. Use during code analysis to remember findings, patterns, vulnerabilities, and architecture insights.
---

# Memory Persistence for Code Analysis Agents

Persist code analysis findings across agent sessions using memory-system-deploy. Build a shared knowledge graph that multiple agents can verify, search, and extend collaboratively.

## When to Use This Skill

- Analyzing large codebases where findings should persist between sessions
- Multiple agents working on the same codebase collaboratively
- Building a knowledge graph of code relationships and patterns
- Tracking vulnerabilities, bugs, or code smells across sessions
- Remembering architecture decisions and design patterns
- Cross-validating findings between different agents
- Learning from previous analysis iterations

## Prerequisites

### 1. Start Memory System Services

Ensure the memory-system-deploy is running on your Windows system:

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
{"status": "healthy", "components": {"vector_store": "ok", "knowledge_graph": "ok", "session": "inactive"}}
```

### 2. Service Endpoints

| Service | Port | Dashboard |
|---------|------|-----------|
| Memory API | 8000 | - |
| Neo4j Browser | 7474, 7687 | http://localhost:7474 |
| Qdrant Dashboard | 6333 | http://localhost:6333/dashboard |
| Redis | 6379 | - |

## Core Memory Operations

### 1. Initialize Memory Session

Start a memory session before beginning code analysis:

```python
import requests
import uuid

API_BASE = "http://localhost:8000"

def start_session(agent_name: str) -> str:
    """Initialize a new memory session for the agent."""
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

Store findings with proper entity and metadata:

```python
from datetime import datetime

def store_code_memory(
    session_id: str,
    entity: str,          # File, class, function, or component name
    fact: str,             # The finding/discovery
    memory_type: str,      # Type of analysis
    relationships: list = None,  # Related entities
    metadata: dict = None  # Additional context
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

    if relationships:
        payload["relationships"] = relationships

    response = requests.post(f"{API_BASE}/fact", json=payload)
    return response.json().get("memory_id")

# Examples of storing different memory types
```

**Examples: Storing Different Memory Types**

```python
# 1. Pattern Detection
store_code_memory(
    session_id=session_id,
    entity="PurchaseOrderController",
    fact="Uses repository pattern with dependency injection for data access",
    memory_type="pattern",
    relationships=[
        {"type": "USES", "target": "IOrderRepository"},
        {"type": "LOCATED_IN", "target": "Controllers"}
    ],
    metadata={"pattern": "repository", "quality": "good"}
)

# 2. Vulnerability Finding
# ❌ BAD - Missing relationships
store_code_memory(
    session_id=session_id,
    entity="AuthController.cs:142",
    fact="SQL injection vulnerability - user input directly concatenated into query string",
    memory_type="security",
    metadata={
        "severity": "critical",
        "cwe": "CWE-89",
        "line": 142,
        "file": "AuthController.cs"
    }
)

# ✅ GOOD - Includes relationships
related_auth = retrieve_memories("authentication", limit=5)
if related_auth:
    store_code_memory(
        session_id=session_id,
        entity="AuthController.cs:142",
        fact="SQL injection vulnerability - user input directly concatenated into query string",
        memory_type="security",
        relationships=[
            {"memory_id": related_auth[0]["memory_id"], "type": "EXTENDS", "reason": "Same authentication flow"}
        ],
        metadata={
            "severity": "critical",
            "cwe": "CWE-89",
            "line": 142,
            "file": "AuthController.cs"
        }
    )

# 3. Architecture Relationship
store_code_memory(
    session_id=session_id,
    entity="OrderService",
    fact="Application service that orchestrates order creation and validation",
    memory_type="architecture",
    relationships=[
        {"type": "DEPENDS_ON", "target": "IOrderRepository"},
        {"type": "USES", "target": "IEmailService"},
        {"type": "HANDLES", "target": "CreateOrderCommand"}
    ],
    metadata={"layer": "application"}
)

# 4. Business Rule
# ❌ BAD - Missing relationships
store_code_memory(
    session_id=session_id,
    entity="PurchaseOrder",
    fact="Purchase orders over 10000 require manager approval",
    memory_type="business_rule",
    metadata={"rule_type": "approval", "threshold": 10000}
)

# ✅ GOOD - Includes relationships
related_purchase = retrieve_memories("purchase order validation")
store_code_memory(
    session_id=session_id,
    entity="PurchaseOrder",
    fact="Purchase orders over 10000 require manager approval",
    memory_type="business_rule",
    relationships=[
        {"memory_id": related_purchase[0]["memory_id"], "type": "RELATED_TO", "reason": "Same domain entity"}
    ],
    metadata={"rule_type": "approval", "threshold": 10000}
)

# 5. Code Smell
# ❌ BAD - Missing relationships
store_code_memory(
    session_id=session_id,
    entity="OrderValidator",
    fact="God method - ValidateOrder() is 500 lines with multiple responsibilities",
    memory_type="code_smell",
    metadata={"smell": "god_method", "lines": 500}
)

# ✅ GOOD - Includes relationships
related_validation = retrieve_memories("validation logic")
store_code_memory(
    session_id=session_id,
    entity="OrderValidator",
    fact="God method - ValidateOrder() is 500 lines with multiple responsibilities",
    memory_type="code_smell",
    relationships=[
        {"memory_id": related_validation[0]["memory_id"], "type": "EXTENDS", "reason": "Adds detail to validation"}
    ],
    metadata={"smell": "god_method", "lines": 500}
)

# 6. Technology Stack
store_code_memory(
    session_id=session_id,
    entity="PurchaseManagement",
    fact="Built with .NET 8, Clean Architecture, DDD patterns, Dapr Workflow",
    memory_type="tech_stack",
    metadata={
        "framework": ".NET 8",
        "pattern": "clean_architecture",
        "workflow": "dapr"
    }
)
```

### 3. Retrieve Relevant Memories

Search semantically for relevant findings:

```python
def retrieve_memories(query: str, limit: int = 10, entity_filter: str = None) -> list:
    """Retrieve memories relevant to the query."""
    payload = {"query": query, "limit": limit}
    if entity_filter:
        payload["entity_filter"] = entity_filter

    response = requests.post(f"{API_BASE}/retrieve", json=payload)
    return response.json().get("results", [])

# Examples
vulnerabilities = retrieve_memories("SQL injection vulnerabilities", limit=20)
patterns = retrieve_memories("repository pattern implementation")
architecture = retrieve_memories("order processing flow")
```

### 4. Get Complete Entity Context

Retrieve all memories and relationships for an entity:

```python
def get_entity_context(entity_id: str) -> dict:
    """Get complete context including all memories and relationships."""
    response = requests.get(f"{API_BASE}/entity/{entity_id}")
    return response.json()

# Example
order_context = get_entity_context("PurchaseOrder")
# Returns: entity info, all memories, all relationships
```

## ⭐ Critical: Auto-Connect Memories for Knowledge Graph

### Problem: Isolated Memories

**A memory without relationships is a data point, not knowledge.**

When memories are stored without `relationships` or `relatedMemoryIds`, they become isolated nodes in the knowledge graph. This defeats the purpose of building a connected, searchable knowledge base.

### Solution: Always Connect Before Storing

**Use the `store_with_auto_connect()` method to automatically discover and link related memories:**

```python
from memory_persistence import MemoryClient

client = MemoryClient()
session_id = client.start_session("code-analyzer")

# ✅ BEST: Auto-connect to related memories
result = client.store_with_auto_connect(
    session_id=session_id,
    entity="OrderService.cs",
    fact="Implements saga pattern for distributed transaction coordination",
    memory_type="pattern",
    auto_connect=True,  # Automatically find and link related memories
    similarity_threshold=0.6  # Connect to memories with 60%+ similarity
)

print(f"Created memory with {result.connections_created} auto-connections")
# Output: Created memory with 3 auto-connections
```

### Manual Connection Pattern

If you need more control over which memories to connect:

```python
# 1. Search for related memories first
related = client.retrieve("saga pattern distributed transaction", limit=10)

# 2. Filter by relevance
highly_related = [r for r in related if r.score > 0.7]

# 3. Store with manual relationships
if highly_related:
    relationships = [
        {
            "memory_id": r.memory_id,
            "type": "SUPPORTS" if r.score > 0.85 else "RELATED_TO",
            "strength": r.score
        }
        for r in highly_related[:5]  # Limit to top 5
    ]

    client.store(
        session_id=session_id,
        entity="OrderService.cs",
        fact="Implements saga pattern for distributed transaction coordination",
        memory_type="pattern",
        relationships=relationships
    )
```

### Relationship Type Guidelines

Choose the right relationship type based on similarity and context:

| Similarity Score | Relationship Type | When to Use |
|-------------------|-------------------|---------------|
| > 0.85 | `SUPPORTS` | Nearly identical or strongly confirming |
| 0.70 - 0.85 | `RELATED_TO` | Same topic, different aspect |
| < 0.50 | Don't connect | Too dissimilar |
| Same entity, different fact | `EXTENDS` | Adds detail to existing |
| Same entity, contradictory | `CONTRADICTS` | Conflicts with existing |
| Broader scope | `GENERALIZES` | Current is more general |
| Narrower scope | `SPECIALIZES` | Current is more specific |

### Fixing Existing Isolated Memories

To backfill relationships for memories that were stored without connections:

```python
# This requires API support for updating relationships
# See client.backfill_relationships() method

# For now, manually update isolated memories:
stats = client.backfill_relationships(
    session_id=session_id,
    similarity_threshold=0.6,
    dry_run=False  # Set to True to preview changes
)

print(f"Updated {stats['memories_updated']} memories "
      f"with {stats['relationships_created']} new relationships")
```

### Best Practices Summary

1. **✅ ALWAYS** use `store_with_auto_connect()` by default
2. **✅ ALWAYS** search for related memories before storing
3. **✅ ALWAYS** establish bidirectional relationships
4. **✅ ALWAYS** include relationship metadata (reason, strength)
5. **✅ NEVER** store a memory without at least one relationship (if related memories exist)
6. **✅定期** run backfill to fix isolated memories

## Cross-Agent Memory Verification

### Verification Protocol

When multiple agents analyze the same codebase, they can verify each other's memories:

```python
class MemoryVerifier:
    """Verify and validate memories from other agents."""

    def __init__(self, api_base: str = "http://localhost:8000"):
        self.api_base = api_base

    def verify_memory_correctness(self, memory_id: str, agent_id: str) -> dict:
        """
        Verify if a stored memory is still correct by re-examining the code.

        Returns:
            {valid: bool, confidence: float, notes: str}
        """
        # 1. Retrieve the original memory
        # 2. Re-examine the code location
        # 3. Compare findings
        # 4. Update memory status
        pass

    def check_memory_helpfulness(self, memory: dict, context: dict) -> float:
        """
        Rate how helpful a memory is for current analysis (0-1).

        Consider:
        - Relevance to current task
        - Accuracy of information
        - Completeness of context
        - Actionability
        """
        score = 0.0
        # Implementation depends on context
        return score

    def find_related_memories(self, memory: dict) -> list:
        """Find memories that relate to the given memory."""
        return retrieve_memories(memory["fact"], limit=10)

    def resolve_conflicts(self, memories: list) -> list:
        """
        Resolve conflicting memories from multiple agents.

        Strategy:
        1. Vote by agent count
        2. Most recent timestamp
        3. Higher confidence score
        4. Manual review flag
        """
        # Sort by confidence and recency
        return sorted(memories, key=lambda m: (m.get("confidence", 0), m["timestamp"]), reverse=True)

    def establish_memory_connections(self, new_memory: dict) -> list:
        """
        Find and establish connections between related memories.

        Connection types:
        - REFINES: New memory adds detail to existing
        - CONTRADICTS: New memory conflicts
        - SUPPORTS: New memory confirms existing
        - EXTENDS: New memory expands scope
        """
        related = self.find_related_memories(new_memory)
        connections = []

        for mem in related:
            similarity = self._calculate_similarity(new_memory, mem)
            if similarity > 0.8:
                connections.append({"memory_id": mem["id"], "type": "SUPPORTS", "strength": similarity})
            elif similarity < 0.3:
                connections.append({"memory_id": mem["id"], "type": "CONTRADICTS", "strength": 1-similarity})

        return connections
```

### Cross-Agent Collaboration Pattern

```python
def collaborative_analysis(codebase_path: str, agents: list) -> dict:
    """
    Multiple agents analyze code and verify each other's findings.

    Process:
    1. Each agent independently analyzes and stores memories
    2. Agents retrieve and verify memories from other agents
    3. Conflicts are flagged for resolution
    4. Consensus memories are marked as verified
    """
    session_id = start_session("collaborative_analysis")
    results = {"verified": [], "conflicts": [], "pending": []}

    for agent in agents:
        # Agent analyzes and stores memories
        agent_memories = agent.analyze_and_store(codebase_path, session_id)
        results["pending"].extend(agent_memories)

    # Cross-verification
    for memory in results["pending"]:
        verifications = []
        for agent in agents:
            verification = agent.verify_memory(memory)
            verifications.append(verification)

        # Check consensus
        if all(v["valid"] for v in verifications):
            memory["status"] = "verified"
            memory["verified_by"] = len(verifications)
            results["verified"].append(memory)
        elif any(v["valid"] for v in verifications):
            results["conflicts"].append(memory)
            # Store conflicting findings
            store_code_memory(
                session_id=session_id,
                entity=memory["entity"],
                fact=f"Conflict: {memory['fact']}",
                memory_type="conflict",
                metadata={"conflicting_agents": [v["agent_id"] for v in verifications]}
            )

    return results
```

## Memory Schema for Code Analysis

### Standard Metadata Fields

```python
MEMORY_METADATA_SCHEMA = {
    # Required fields
    "type": str,           # Memory type (see below)
    "timestamp": str,       # ISO 8601 timestamp
    "session_id": str,      # Agent session identifier
    "agent_id": str,        # Agent identifier

    # Optional context fields
    "severity": str,        # For issues: critical, high, medium, low
    "confidence": float,    # 0.0 - 1.0 certainty level
    "file": str,           # Source file path
    "line": int,           # Line number
    "language": str,       # Programming language
    "framework": str,      # Framework used
    "pattern": str,        # Design pattern name
    "category": str,       # Category (security, performance, etc.)
    "cwe": str,            # CWE ID for security issues
    "verified": bool,      # Whether verified by other agents
    "verified_by": list,    # List of verifying agent IDs
    "status": str          # pending, verified, rejected, deprecated
}
```

### Memory Types

| Type | Description | Example Metadata |
|------|-------------|------------------|
| `pattern` | Design pattern detection | pattern, quality |
| `security` | Vulnerability/issue | severity, cwe, cvss |
| `architecture` | Architecture relationship | layer, dependency_type |
| `business_rule` | Business logic rule | rule_type, condition |
| `code_smell` | Code quality issue | smell, complexity, lines |
| `tech_stack` | Technology/framework usage | framework, version |
| `refactor` | Suggested refactoring | type, priority |
| `relationship` | Component relationship | relationship_type |
| `conflict` | Conflicting findings | conflicting_agents |
| `verified` | Cross-verified memory | verification_count |

### Relationship Types

```python
RELATIONSHIP_TYPES = {
    # Code structure
    "USES": "Component A uses Component B",
    "DEPENDS_ON": "Component A depends on Component B",
    "CONTAINS": "Component A contains Component B",
    "INHERITS": "Class A inherits from Class B",
    "IMPLEMENTS": "Class A implements Interface B",

    # Memory relationships
    "SUPPORTS": "Memory A supports Memory B",
    "CONTRADICTS": "Memory A contradicts Memory B",
    "REFINES": "Memory A adds detail to Memory B",
    "EXTENDS": "Memory A expands scope of Memory B",
    "RELATED_TO": "Memory A is related to Memory B",

    # Location
    "LOCATED_IN": "Component is located in module/folder",
    "CALLS": "Function A calls Function B",
    "HANDLES": "Component A handles Event B"
}
```

## Best Practices

### ⭐ 0. ALWAYS Connect Memories (Most Critical)

**A memory without relationships is useless for knowledge graph building.**

```python
# ✅ CORRECT: Use auto-connect by default
result = client.store_with_auto_connect(
    session_id=session_id,
    entity="OrderService",
    fact="Orchestrates order creation workflow",
    memory_type="architecture",
    auto_connect=True  # This should be DEFAULT behavior
)

# ❌ WRONG: Storing without relationships
client.store(
    session_id=session_id,
    entity="OrderService",
    fact="Orchestrates order creation workflow",
    memory_type="architecture"
    # No relationships! This memory becomes isolated!
)
```

**Mandatory Rules:**
1. Use `store_with_auto_connect()` by default for ALL memory storage
2. If manual relationships are specified, still search for additional ones
3. Never store a memory without checking for related memories first
4. Aim for at least 2-3 relationships per memory
5. Establish bidirectional relationships where appropriate

### 1. Entity Naming Conventions

Use consistent, descriptive entity names:

```python
# Good - Specific and findable
entity = "PurchaseOrder.Create"
entity = "PurchaseOrderController.cs:142"
entity = "OrderService.ValidateOrder"

# Avoid - Too vague
entity = "controller"
entity = "method"
```

### 2. Memory Granularity

Store memories at appropriate granularity levels:

```python
# High-level architecture
store_code_memory(entity="PurchaseManagement", fact="Uses Clean Architecture with DDD", ...)

# Component-level
store_code_memory(entity="OrderService", fact="Orchestrates order creation workflow", ...)

# Detailed findings
store_code_memory(entity="OrderService.cs:156", fact="Potential null reference exception", ...)
```

### 3. Relationship Building

Always specify relationships when possible:

```python
relationships = [
    {"type": "USES", "target": "IOrderRepository"},
    {"type": "USES", "target": "IEmailService"},
    {"type": "HANDLES", "target": "OrderCreatedEvent"}
]
```

### 4. Confidence Scoring

Rate your confidence in each memory:

```python
metadata = {
    "confidence": 0.95,  # High certainty
    "reason": "Direct code observation"
}

# Lower confidence for inference
metadata = {
    "confidence": 0.6,
    "reason": "Inferred from naming conventions"
}
```

### 5. Timestamp Tracking

Always include timestamps for temporal analysis:

```python
metadata = {
    "timestamp": datetime.now().isoformat(),
    "code_last_modified": "2025-01-15T10:30:00Z"
}
```

### 6. Verification Before Storage

Before storing important memories, verify with existing knowledge:

```python
def store_with_verification(session_id: str, entity: str, fact: str, **kwargs):
    # Check for similar existing memories
    existing = retrieve_memories(fact, limit=5)

    if existing:
        # Check for conflicts
        for mem in existing:
            if is_contradiction(fact, mem["fact"]):
                # Flag for review
                kwargs["metadata"]["conflicts_with"] = mem["id"]
                kwargs["metadata"]["status"] = "needs_review"

    return store_code_memory(session_id, entity, fact, **kwargs)
```

### 7. Regular Memory Consolidation

Periodically review and consolidate related memories:

```python
def consolidate_memories(entity: str, session_id: str):
    """Combine related memories into consolidated knowledge."""
    context = get_entity_context(entity)

    # Group by type
    by_type = {}
    for mem in context["memories"]:
        mem_type = mem["metadata"].get("type")
        if mem_type not in by_type:
            by_type[mem_type] = []
        by_type[mem_type].append(mem)

    # Create consolidated summaries
    for mem_type, memories in by_type.items():
        if len(memories) > 3:
            summary = summarize_memories(memories)
            store_code_memory(
                session_id=session_id,
                entity=entity,
                fact=summary,
                memory_type="consolidated",
                metadata={"source_memories": [m["id"] for m in memories]}
            )
```

## Example Workflow

### Complete Analysis Session

```python
from memory_persistence import MemoryClient

# 1. Initialize
client = MemoryClient(api_base="http://localhost:8000")
session_id = client.start_session("security-analyzer")

# 2. Before analysis, check existing memories
existing = client.retrieve("authentication security vulnerabilities")

# 3. During analysis, store findings
client.store(
    session_id=session_id,
    entity="AuthController.cs",
    fact="Missing authentication on UserDelete endpoint",
    memory_type="security",
    metadata={"severity": "critical", "line": 89}
)

# 4. After analysis, check for patterns
patterns = client.retrieve("authentication patterns")

# 5. Verify against other agents' findings
other_agents = client.retrieve_by_agent("code-reviewer")
for finding in other_agents:
    if finding["entity"] == "AuthController.cs":
        # Cross-reference and build consensus
        if finding["fact"] != "Missing authentication on UserDelete endpoint":
            client.store(
                session_id=session_id,
                entity="AuthController.cs",
                fact=f"Difference in analysis: {finding['fact']}",
                memory_type="conflict",
                metadata={"other_agent": "code-reviewer"}
            )

# 6. Get complete context for report
auth_context = client.get_entity_context("AuthController")
```

## Windows-Specific Configuration

### Path Handling

On Windows, use absolute paths for file entities:

```python
import os

def normalize_path(path: str) -> str:
    """Convert Windows path to consistent entity ID."""
    return os.path.normpath(os.path.abspath(path)).replace("\\", "/")

# Usage
entity = normalize_path("D:\\code\\purchase-management\\src\\Controllers\\AuthController.cs")
```

### Docker Desktop on Windows

Ensure Docker Desktop is running before starting services:

```powershell
# Check Docker status
docker version

# Start services
cd D:\code\memory-system-deploy
docker-compose up -d

# Verify
docker ps
```

### Environment Variables

Create `.env` file in memory-system-deploy:

```env
# Windows paths may need forward slashes
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=memoryPassword123
QDRANT_HOST=localhost
QDRANT_PORT=6333
REDIS_HOST=localhost
REDIS_PORT=6379
OLLAMA_BASE_URL=http://localhost:11434
```

## Troubleshooting

### API Connection Issues

```python
import requests

def test_connection():
    try:
        response = requests.get("http://localhost:8000/health", timeout=5)
        return response.status_code == 200
    except requests.exceptions.ConnectionError:
        print("Memory API not reachable. Start services with: docker-compose up -d")
        return False
```

### Docker Issues on Windows

```powershell
# Restart Docker Desktop
Restart-Service docker

# Rebuild containers
cd D:\code\memory-system-deploy
docker-compose down
docker-compose build
docker-compose up -d

# View logs
docker-compose logs -f memory-api
```

### Session Timeout

Sessions expire after `MEMORY_MAX_SESSION_DURATION` (default 3600s). Start new sessions for long-running analysis:

```python
import time

def manage_long_session(agent_name: str):
    session_id = start_session(agent_name)
    start_time = time.time()

    while time.time() - start_time < 3500:  # Refresh before timeout
        # Do work
        store_code_memory(session_id, ...)

        # Check if refresh needed
        if time.time() - start_time > 3400:
            # Refresh session
            session_id = start_session(agent_name)
            start_time = time.time()
```

## Integration with Analysis Tools

### Git Integration

Track memories alongside code changes:

```python
def store_git_context(session_id: str, file_path: str):
    """Store git history context with file analysis."""
    import subprocess

    # Get last commit info
    commit_hash = subprocess.check_output(
        ["git", "log", "-1", "--pretty=%H", file_path]
    ).decode().strip()

    commit_date = subprocess.check_output(
        ["git", "log", "-1", "--pretty=%ci", file_path]
    ).decode().strip()

    store_code_memory(
        session_id=session_id,
        entity=file_path,
        fact=f"Last modified in commit {commit_hash[:8]} on {commit_date}",
        memory_type="git_context",
        metadata={"commit_hash": commit_hash, "commit_date": commit_date}
    )
```

### CI/CD Integration

```python
def analyze_pull_request(pr_number: int, files: list):
    """Analyze PR and store memories for team reference."""
    session_id = start_session(f"pr-{pr_number}")

    for file_path in files:
        # Analyze changes
        findings = analyze_file_changes(file_path)

        # Store with PR context
        for finding in findings:
            store_code_memory(
                session_id=session_id,
                entity=file_path,
                fact=finding["description"],
                memory_type="pr_review",
                metadata={
                    "pr_number": pr_number,
                    "line": finding.get("line"),
                    "category": finding.get("category")
                }
            )
```

## Summary

This skill enables agents to:

1. **Persist findings** across sessions using memory-system-deploy
2. **Search semantically** for related code patterns and issues
3. **Build knowledge graphs** of code relationships
4. **Verify collaboratively** with cross-agent validation
5. **Track temporally** how code evolves
6. **Learn continuously** from previous analysis

By using this skill consistently, agents build a shared intelligence that grows with each analysis session, reducing redundant work and increasing insight quality.
