"""
Memory Persistence Client for Code Analysis Agents

A Python client for interacting with memory-system-deploy API.
Simplifies storing and retrieving code analysis memories.
"""

import requests
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, asdict


@dataclass
class MemoryStoreResult:
    """Result of storing a memory."""
    success: bool
    memory_id: Optional[str] = None
    message: str = ""


@dataclass
class MemoryResult:
    """A retrieved memory."""
    memory_id: str
    text: str
    entity: str
    score: float
    timestamp: str
    metadata: Dict[str, Any]


class MemoryClient:
    """
    Client for memory-system-deploy API.

    Usage:
        client = MemoryClient()
        session_id = client.start_session("my-agent")
        client.store(session_id, "MyClass.cs", "Uses singleton pattern", "pattern")
        results = client.retrieve("singleton pattern")
    """

    def __init__(self, api_base: str = "http://localhost:8000", timeout: int = 30):
        """
        Initialize the memory client.

        Args:
            api_base: Base URL of the memory API
            timeout: Request timeout in seconds
        """
        self.api_base = api_base.rstrip("/")
        self.timeout = timeout
        self._check_connection()

    def _check_connection(self) -> bool:
        """Check if the memory API is accessible."""
        try:
            response = requests.get(f"{self.api_base}/health", timeout=5)
            if response.status_code != 200:
                print(f"Warning: Memory API health check returned {response.status_code}")
            return True
        except requests.exceptions.ConnectionError:
            print("Warning: Cannot connect to memory API at", self.api_base)
            print("Start services with: cd D:\\code\\memory-system-deploy && docker-compose up -d")
            return False

    def start_session(self, agent_name: str) -> str:
        """
        Initialize a new memory session for an agent.

        Args:
            agent_name: Name/identifier of the agent

        Returns:
            Session ID for tracking memories
        """
        session_id = f"agent_{agent_name}_{uuid.uuid4()}"
        try:
            response = requests.post(
                f"{self.api_base}/session",
                json={"session_id": session_id},
                timeout=self.timeout
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            print(f"Warning: Failed to start session: {e}")

        return session_id

    def store(
        self,
        session_id: str,
        entity: str,
        fact: str,
        memory_type: str,
        relationships: Optional[List[Dict[str, str]]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> MemoryStoreResult:
        """
        Store a code analysis memory.

        Args:
            session_id: Agent's session ID
            entity: File, class, function, or component name
            fact: The finding/discovery to store
            memory_type: Type of memory (pattern, security, architecture, etc.)
            relationships: Optional list of related entities
            metadata: Optional additional context

        Returns:
            MemoryStoreResult with success status and memory_id
        """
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

        try:
            response = requests.post(
                f"{self.api_base}/fact",
                json=payload,
                timeout=self.timeout
            )
            response.raise_for_status()
            data = response.json()
            return MemoryStoreResult(
                success=True,
                memory_id=data.get("memory_id"),
                message="Memory stored successfully"
            )
        except requests.exceptions.RequestException as e:
            return MemoryStoreResult(
                success=False,
                message=f"Failed to store memory: {e}"
            )

    def retrieve(
        self,
        query: str,
        limit: int = 10,
        entity_filter: Optional[str] = None
    ) -> List[MemoryResult]:
        """
        Retrieve memories semantically related to the query.

        Args:
            query: Natural language query
            limit: Maximum number of results
            entity_filter: Optional entity ID to filter by

        Returns:
            List of MemoryResult objects, sorted by relevance
        """
        payload = {"query": query, "limit": limit}
        if entity_filter:
            payload["entity_filter"] = entity_filter

        try:
            response = requests.post(
                f"{self.api_base}/retrieve",
                json=payload,
                timeout=self.timeout
            )
            response.raise_for_status()
            data = response.json()

            results = []
            for r in data.get("results", []):
                results.append(MemoryResult(
                    memory_id=r.get("memory_id", ""),
                    text=r.get("text", ""),
                    entity=r.get("entity", ""),
                    score=r.get("score", 0.0),
                    timestamp=r.get("timestamp", ""),
                    metadata=r.get("metadata", {})
                ))
            return results
        except requests.exceptions.RequestException as e:
            print(f"Failed to retrieve memories: {e}")
            return []

    def get_entity_context(self, entity_id: str) -> Dict[str, Any]:
        """
        Get complete context for an entity including all memories and relationships.

        Args:
            entity_id: Entity identifier

        Returns:
            Dictionary with entity info, memories, and relationships
        """
        try:
            response = requests.get(
                f"{self.api_base}/entity/{entity_id}",
                timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Failed to get entity context: {e}")
            return {}

    def store_with_auto_connect(
        self,
        session_id: str,
        entity: str,
        fact: str,
        memory_type: str,
        auto_connect: bool = True,
        similarity_threshold: float = 0.6,
        relationships: Optional[List[Dict[str, str]]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> MemoryStoreResult:
        """
        Store a memory and automatically establish connections to related memories.

        **IMPORTANT**: This method should be the DEFAULT for storing memories to ensure
        knowledge graph connectivity. Manual relationship specification is optional but recommended.

        Args:
            session_id: Agent's session ID
            entity: File, class, function, or component name
            fact: The finding/discovery to store
            memory_type: Type of memory (pattern, security, architecture, etc.)
            auto_connect: Whether to automatically search and link related memories (default: True)
            similarity_threshold: Minimum similarity score (0-1) to establish SUPPORTS relationship
            relationships: Optional manual relationships (merged with auto-discovered ones)
            metadata: Optional additional context

        Returns:
            MemoryStoreResult with success status and auto-connection statistics

        Example:
            ```python
            # Automatically find and link to related memories
            result = client.store_with_auto_connect(
                session_id=session_id,
                entity="OrderService.cs",
                fact="Implements saga pattern for order orchestration",
                memory_type="pattern"
            )
            print(f"Created memory with {result.connections_created} auto-connections")
            ```
        """
        # 1. Search for related memories first
        discovered_relationships = []
        connections_created = 0

        if auto_connect:
            related_memories = self.retrieve(fact, limit=10)

            for mem in related_memories:
                if mem.score >= similarity_threshold:
                    # Determine relationship type based on similarity
                    if mem.score > 0.85:
                        rel_type = "SUPPORTS"
                    elif mem.score > 0.7:
                        rel_type = "RELATED_TO"
                    else:
                        rel_type = "RELATED_TO"

                    discovered_relationships.append({
                        "memory_id": mem.memory_id,
                        "type": rel_type,
                        "strength": mem.score,
                        "auto_discovered": True
                    })
                    connections_created += 1

        # 2. Merge manual and auto-discovered relationships
        all_relationships = (relationships or []) + discovered_relationships

        # 3. Enhance metadata with connection info
        enhanced_metadata = metadata or {}
        if auto_connect:
            enhanced_metadata.update({
                "auto_connected": True,
                "connections_found": connections_created,
                "similarity_threshold": similarity_threshold
            })

        # 4. Store the memory with all relationships
        result = self.store(
            session_id=session_id,
            entity=entity,
            fact=fact,
            memory_type=memory_type,
            relationships=all_relationships if all_relationships else None,
            metadata=enhanced_metadata
        )

        # 5. Add connection statistics to result
        if result.success:
            result.connections_created = connections_created
            result.auto_discovered = discovered_relationships

        return result

    def store_pattern(
        self,
        session_id: str,
        entity: str,
        pattern_name: str,
        description: str,
        quality: str = "unknown",
        relationships: Optional[List[Dict[str, str]]] = None
    ) -> MemoryStoreResult:
        """
        Store a design pattern detection.

        Args:
            session_id: Agent's session ID
            entity: Component where pattern was found
            pattern_name: Name of the design pattern
            description: Description of how it's used
            quality: Assessment (good, bad, unknown)
            relationships: Related components
        """
        return self.store(
            session_id=session_id,
            entity=entity,
            fact=f"Pattern: {pattern_name} - {description}",
            memory_type="pattern",
            relationships=relationships,
            metadata={"pattern": pattern_name, "quality": quality}
        )

    def store_vulnerability(
        self,
        session_id: str,
        entity: str,
        vulnerability: str,
        severity: str = "medium",
        line: Optional[int] = None,
        cwe: Optional[str] = None,
        file_path: Optional[str] = None,
        relationships: Optional[List[Dict[str, str]]] = None
    ) -> MemoryStoreResult:
        """
        Store a security vulnerability finding.

        Args:
            session_id: Agent's session ID
            entity: Component/file with vulnerability
            vulnerability: Description of the vulnerability
            severity: critical, high, medium, low
            line: Line number if applicable
            cwe: CWE identifier
            file_path: Full file path
            relationships: Related memories to link to
        """
        metadata = {"severity": severity}
        if line:
            metadata["line"] = line
        if cwe:
            metadata["cwe"] = cwe
        if file_path:
            metadata["file"] = file_path

        return self.store(
            session_id=session_id,
            entity=entity,
            fact=f"Security issue: {vulnerability}",
            memory_type="security",
            relationships=relationships,
            metadata=metadata
        )

    def store_architecture(
        self,
        session_id: str,
        entity: str,
        description: str,
        layer: str,
        relationships: Optional[List[Dict[str, str]]] = None
    ) -> MemoryStoreResult:
        """
        Store an architecture relationship or component info.

        Args:
            session_id: Agent's session ID
            entity: Component name
            description: Architecture description
            layer: Architecture layer (domain, application, infrastructure, etc.)
            relationships: Related components
        """
        return self.store(
            session_id=session_id,
            entity=entity,
            fact=description,
            memory_type="architecture",
            relationships=relationships,
            metadata={"layer": layer}
        )

    def store_code_smell(
        self,
        session_id: str,
        entity: str,
        smell_type: str,
        description: str,
        severity: str = "medium",
        relationships: Optional[List[Dict[str, str]]] = None,
        **kwargs
    ) -> MemoryStoreResult:
        """
        Store a code smell finding.

        Args:
            session_id: Agent's session ID
            entity: Component with code smell
            smell_type: Type of smell (god_method, duplicate_code, etc.)
            description: Description of the issue
            severity: How severe the smell is
            relationships: Related memories to link to
            **kwargs: Additional metadata (lines, complexity, etc.)
        """
        metadata = {"smell": smell_type, "severity": severity, **kwargs}
        return self.store(
            session_id=session_id,
            entity=entity,
            fact=f"Code smell ({smell_type}): {description}",
            memory_type="code_smell",
            relationships=relationships,
            metadata=metadata
        )

    def store_business_rule(
        self,
        session_id: str,
        entity: str,
        rule: str,
        rule_type: str = "validation",
        relationships: Optional[List[Dict[str, str]]] = None,
        **kwargs
    ) -> MemoryStoreResult:
        """
        Store a discovered business rule.

        Args:
            session_id: Agent's session ID
            entity: Component enforcing the rule
            rule: Description of the business rule
            rule_type: Type of rule (validation, approval, calculation, etc.)
            relationships: Related memories to link to
            **kwargs: Additional metadata
        """
        return self.store(
            session_id=session_id,
            entity=entity,
            fact=f"Business rule: {rule}",
            memory_type="business_rule",
            relationships=relationships,
            metadata={"rule_type": rule_type, **kwargs}
        )

    def get_all_by_type(
        self,
        memory_type: str,
        limit: int = 50
    ) -> List[MemoryResult]:
        """
        Retrieve all memories of a specific type.

        Args:
            memory_type: Type of memory to retrieve
            limit: Maximum number of results

        Returns:
            List of memories of the specified type
        """
        # Use semantic search with the type as query
        return self.retrieve(f"type:{memory_type}", limit=limit)

    def get_vulnerabilities(
        self,
        severity: Optional[str] = None,
        limit: int = 50
    ) -> List[MemoryResult]:
        """Get all security vulnerabilities, optionally filtered by severity."""
        query = "security vulnerability" if not severity else f"security vulnerability {severity}"
        results = self.retrieve(query, limit=limit)
        if severity:
            results = [r for r in results if r.metadata.get("severity") == severity]
        return results

    def get_patterns(self, limit: int = 50) -> List[MemoryResult]:
        """Get all detected design patterns."""
        return self.retrieve("design pattern", limit=limit)

    def get_code_smells(self, limit: int = 50) -> List[MemoryResult]:
        """Get all code smells."""
        return self.retrieve("code smell quality issue", limit=limit)

    def backfill_relationships(
        self,
        session_id: str,
        similarity_threshold: float = 0.5,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Backfill missing relationships for existing memories.

        **IMPORTANT**: Use this to fix memories that were stored without relationships.
        This is especially useful for migrating isolated memories into a connected knowledge graph.

        Args:
            session_id: Agent's session ID
            similarity_threshold: Minimum similarity to establish relationships (default: 0.5)
            dry_run: If True, only report what would be changed without actually updating

        Returns:
            Dictionary with statistics:
                - memories_processed: Number of memories checked
                - relationships_created: Total relationships added
                - memories_updated: Number of memories that received new relationships
                - unchanged: Number of memories that already had relationships

        Example:
            ```python
            # Backfill relationships for all existing memories
            stats = client.backfill_relationships(
                session_id=session_id,
                similarity_threshold=0.6
            )
            print(f"Updated {stats['memories_updated']} memories "
                  f"with {stats['relationships_created']} new relationships")
            ```
        """
        # This would require API support to:
        # 1. Get all memories without relationships
        # 2. For each memory, find similar memories
        # 3. Update the memory with new relationships
        #
        # For now, this is a placeholder that documents the intended behavior

        print("Note: backfill_relationships requires API support for:")
        print("  - GET /facts?without_relationships=true")
        print("  - PUT /fact/{memory_id}/relationships")
        print("")
        print("Please implement these endpoints in memory-system-deploy backend")

        return {
            "memories_processed": 0,
            "relationships_created": 0,
            "memories_updated": 0,
            "unchanged": 0,
            "api_required": True
        }


class MemoryVerifier:
    """
    Verify and validate memories from multiple agents.

    Enables cross-agent collaboration for memory validation.
    """

    def __init__(self, client: MemoryClient):
        """
        Initialize the verifier.

        Args:
            client: MemoryClient instance for API access
        """
        self.client = client

    def check_for_conflicts(self, memory: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Check if a memory conflicts with existing memories.

        Args:
            memory: Memory to check for conflicts

        Returns:
            List of potentially conflicting memories
        """
        related = self.client.retrieve(memory["fact"], limit=10)
        conflicts = []

        for existing in related:
            if self._are_conflicting(memory, existing):
                conflicts.append(existing)

        return conflicts

    def find_similar_memories(
        self,
        fact: str,
        threshold: float = 0.7
    ) -> List[MemoryResult]:
        """
        Find memories similar to the given fact.

        Args:
            fact: The fact to compare against
            threshold: Minimum similarity score (0-1)

        Returns:
            List of similar memories above threshold
        """
        results = self.client.retrieve(fact, limit=20)
        return [r for r in results if r.score >= threshold]

    def suggest_connections(
        self,
        memory: Dict[str, Any]
    ) -> List[Dict[str, str]]:
        """
        Suggest connections to related memories.

        Args:
            memory: Memory to find connections for

        Returns:
            List of suggested connections with types
        """
        related = self.client.retrieve(memory["fact"], limit=15)
        connections = []

        for mem in related:
            if mem.score > 0.8:
                connections.append({
                    "memory_id": mem.memory_id,
                    "type": "SUPPORTS",
                    "strength": mem.score
                })
            elif mem.score < 0.3:
                connections.append({
                    "memory_id": mem.memory_id,
                    "type": "CONTRADICTS",
                    "strength": 1 - mem.score
                })
            elif mem.score > 0.5:
                connections.append({
                    "memory_id": mem.memory_id,
                    "type": "RELATED_TO",
                    "strength": mem.score
                })

        return connections

    def _are_conflicting(self, mem1: Dict[str, Any], mem2: MemoryResult) -> bool:
        """
        Check if two memories are conflicting.

        Simple heuristic: low semantic similarity but same entity.
        """
        if mem1["entity"] != mem2.entity:
            return False
        # If they're about the same entity but very different, might be conflicting
        return mem2.score < 0.4


# Convenience functions for quick usage

_default_client = None


def get_client(api_base: str = "http://localhost:8000") -> MemoryClient:
    """Get or create default memory client instance."""
    global _default_client
    if _default_client is None:
        _default_client = MemoryClient(api_base)
    return _default_client


def quick_store(
    entity: str,
    fact: str,
    memory_type: str,
    session_id: Optional[str] = None
) -> MemoryStoreResult:
    """
    Quick store without managing a client.

    Creates a default session if none provided.
    """
    client = get_client()
    if session_id is None:
        session_id = client.start_session("quick_store")
    return client.store(session_id, entity, fact, memory_type)


def quick_search(query: str, limit: int = 10) -> List[MemoryResult]:
    """Quick search without managing a client."""
    client = get_client()
    return client.retrieve(query, limit=limit)
