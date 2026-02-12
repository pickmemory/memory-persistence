"""
Relationship Builder - Build intelligent relationships between entities.

Provides functions to create entity-to-entity relationships based on
semantic analysis and domain knowledge.
"""

from typing import List, Dict, Any, Optional
import requests


def build_entity_relationships(
    client: Any,
    api_base: str = "http://localhost:8000",
    source: str,
    target: str,
    relationship_type: str,
    reason: Optional[str] = None
) -> Dict[str, Any]:
    """
    Build a single relationship between two entities.

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API
        source: Source entity name
        target: Target entity name
        relationship_type: Type of relationship (INHERITS, PART_OF, etc.)
        reason: Optional explanation for the relationship

    Returns:
        Dictionary with operation result

    Example:
        ```python
        result = build_entity_relationships(
            client=client,
            source="PurchaseOrderPo",
            target="PurchaseOrder",
            relationship_type="PERSISTED_AS",
            reason="EF Core persistence entity for domain aggregate"
        )
        ```
    """
    try:
        # Store a memory that documents this relationship
        fact_text = f"Relationship: {source} --[{relationship_type}]--> {target}"
        if reason:
            fact_text += f"\nReason: {reason}"

        payload = {
            "entity": source,
            "fact": fact_text,
            "metadata": {
                "type": "relationship",
                "relationship_type": relationship_type,
                "target_entity": target,
                "auto_created": True
            },
            "relationships": [
                {"type": relationship_type, "target": target}
            ]
        }

        response = requests.post(
            f"{api_base}/fact",
            json=payload,
            timeout=30
        )

        if response.status_code == 200:
            return {
                "success": True,
                "source": source,
                "target": target,
                "relationship_type": relationship_type,
                "message": "Relationship created successfully"
            }
        else:
            return {
                "success": False,
                "error": f"HTTP {response.status_code}",
                "message": "Failed to create relationship"
            }

    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": "Exception occurred"
        }


def connect_isolated_nodes(
    client: Any,
    api_base: str = "http://localhost:8000",
    isolated_entities: List[Dict[str, Any]],
    similarity_threshold: float = 0.6
) -> Dict[str, Any]:
    """
    Connect isolated nodes by finding semantically related entities.

    For each isolated entity, this function:
    1. Searches for semantically similar memories
    2. Creates relationships based on similarity scores
    3. Uses appropriate relationship types based on similarity level

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API
        isolated_entities: List of entities to connect (from graph_analyzer)
        similarity_threshold: Minimum similarity score (0-1) to establish relationships

    Returns:
        Dictionary with:
        - relationships_created: Total relationships created
        - entities_connected: Number of isolated entities that got connections
        - failed: Number of entities that failed to connect
        - details: List of connection results per entity

    Example:
        ```python
        isolated = graph_analyzer.find_isolated_entities(client, threshold=2)
        results = connect_isolated_nodes(client, isolated, similarity_threshold=0.65)
        print(f"Created {results['relationships_created']} relationships")
        ```
    """
    relationships_created = 0
    entities_connected = 0
    failed = 0
    details = []

    for isolated_entity in isolated_entities:
        entity_name = isolated_entity.get("entity", "")
        if not entity_name:
            failed += 1
            continue

        try:
            # Search for related memories using semantic search
            search_query = entity_name
            response = requests.post(
                f"{api_base}/retrieve",
                json={"query": search_query, "limit": 10},
                timeout=30
            )

            if response.status_code != 200:
                failed += 1
                continue

            data = response.json()
            related_memories = data.get("results", [])

            # Filter out self-matches and apply similarity threshold
            valid_relations = []
            for rel_mem in related_memories:
                score = rel_mem.get("score", 0.0)
                rel_entity = rel_mem.get("entity", "")

                # Skip self and low-similarity matches
                if rel_entity == entity_name or score < similarity_threshold:
                    continue

                # Determine relationship type based on similarity
                if score > 0.85:
                    rel_type = "SUPPORTS"
                elif score > 0.70:
                    rel_type = "RELATED_TO"
                else:
                    rel_type = "RELATED_TO"

                valid_relations.append({
                    "type": rel_type,
                    "target": rel_entity,
                    "strength": score
                })

                relationships_created += 1

            if valid_relations:
                # Create a memory documenting these relationships
                fact_text = f"Auto-connected to {len(valid_relations)} related entities"
                payload = {
                    "entity": entity_name,
                    "fact": fact_text,
                    "metadata": {
                        "type": "auto_connection",
                        "connections_created": len(valid_relations),
                        "similarity_threshold": similarity_threshold
                    },
                    "relationships": valid_relations
                }

                create_response = requests.post(
                    f"{api_base}/fact",
                    json=payload,
                    timeout=30
                )

                if create_response.status_code == 200:
                    entities_connected += 1
                    details.append({
                        "entity": entity_name,
                        "connections": len(valid_relations),
                        "status": "success"
                    })
                else:
                    failed += 1
                    details.append({
                        "entity": entity_name,
                        "connections": 0,
                        "status": f"failed (HTTP {create_response.status_code})"
                    })

        except Exception as e:
            failed += 1
            details.append({
                "entity": entity_name,
                "connections": 0,
                "status": f"error: {str(e)}"
            })

    return {
        "relationships_created": relationships_created,
        "entities_connected": entities_connected,
        "failed": failed,
        "total_processed": len(isolated_entities),
        "success_rate": f"{entities_connected}/{len(isolated_entities)}",
        "details": details
    }


def batch_create_relationships(
    client: Any,
    api_base: str = "http://localhost:8000",
    relationships: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Batch create multiple relationships.

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API
        relationships: List of relationship specifications with keys:
            - source: Source entity
            - target: Target entity
            - type: Relationship type
            - reason: Optional explanation

    Returns:
        Summary with total, created, and failed counts

    Example:
        ```python
        relationships = [
            {"source": "A", "target": "B", "type": "PART_OF"},
            {"source": "C", "target": "D", "type": "USES"},
        ]
        results = batch_create_relationships(client, relationships)
        ```
    """
    created = 0
    failed = 0
    results = []

    for rel in relationships:
        result = build_entity_relationships(
            client=client,
            api_base=api_base,
            source=rel.get("source", ""),
            target=rel.get("target", ""),
            relationship_type=rel.get("type", "RELATED_TO"),
            reason=rel.get("reason")
        )

        if result.get("success"):
            created += 1
        else:
            failed += 1

        results.append(result)

    return {
        "total": len(relationships),
        "created": created,
        "failed": failed,
        "results": results
    }


def create_domain_relationships(
    client: Any,
    api_base: str = "http://localhost:8000",
    domain_entities: Dict[str, List[str]]
) -> Dict[str, Any]:
    """
    Create relationships based on domain knowledge patterns.

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API
        domain_entities: Dictionary mapping entities to their related entities
            Example: {
                "PurchaseOrder": ["BaseAggregateRoot", "PurchaseOrderDetail"],
                "OrderService": ["IOrderRepository", "IEmailService"]
            }

    Returns:
        Batch creation summary

    Example:
        ```python
        domain_map = {
            "PurchaseOrder": ["BaseAggregateRoot"],
            "PurchaseOrderDetail": ["PurchaseOrder"],
            "OrderService": ["IOrderRepository"]
        }
        results = create_domain_relationships(client, domain_map)
        ```
    """
    all_relationships = []

    for source, targets in domain_entities.items():
        for target in targets:
            if source == target:
                continue

            # Infer relationship type from entity names
            rel_type = _infer_relationship_type(source, target)

            all_relationships.append({
                "source": source,
                "target": target,
                "type": rel_type,
                "reason": f"Domain relationship: {source} -> {target}"
            })

    return batch_create_relationships(client, api_base, all_relationships)


def _infer_relationship_type(source: str, target: str) -> str:
    """
    Infer relationship type from entity names.

    Simple heuristic inference based on naming patterns.
    """
    source_lower = source.lower()
    target_lower = target.lower()

    # Po entities → Domain entities
    if source_lower.endswith("po") and not target_lower.endswith("po"):
        return "PERSISTED_AS"
    if target_lower.endswith("po") and not source_lower.endswith("po"):
        return "PERSISTS"  # Reverse

    # Common DDD patterns
    if "aggregate" in target_lower or "root" in target_lower:
        if source_lower in target_lower:
            return "PART_OF"  # E.g., PurchaseOrder → PurchaseOrder
        return "INHERITS"

    # Service → Repository/Service
    if "service" in source_lower:
        if "repository" in target_lower or "service" in target_lower:
            return "USES"
        if "workflow" in target_lower:
            return "GENERATES"

    # Domain service → Aggregate
    if "domainservice" in source_lower:
        return "OPERATES_ON"

    # Default
    return "RELATED_TO"
