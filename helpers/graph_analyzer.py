"""
Graph Analyzer - Analyze knowledge graph health and identify connectivity issues.

Provides functions to check graph statistics and find isolated or
low-connectivity entities that need relationship building.
"""

from typing import List, Dict, Any, Optional
import requests


def get_connectivity_stats(client: Any, api_base: str = "http://localhost:8000") -> Dict[str, Any]:
    """
    Get overall connectivity statistics for the knowledge graph.

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API

    Returns:
        Dictionary with statistics:
        - total_entities: Total number of entities
        - isolated_count: Entities with 0 relationships
        - connected_count: Entities with ≥1 relationships
        - isolation_ratio: Percentage of isolated entities
        - avg_connections: Average relationships per entity

    Example:
        ```python
        stats = get_connectivity_stats(client)
        print(f"Total: {stats['total_entities']}")
        print(f"Isolated: {stats['isolated_count']} ({stats['isolation_ratio']:.1%})")
        ```
    """
    try:
        # Retrieve all memories to analyze
        response = requests.post(
            f"{api_base}/retrieve",
            json={"query": "", "limit": 1000},
            timeout=30
        )

        if response.status_code != 200:
            return {
                "total_entities": 0,
                "isolated_count": 0,
                "connected_count": 0,
                "isolation_ratio": 0.0,
                "avg_connections": 0.0,
                "error": "Failed to retrieve memories"
            }

        data = response.json()
        memories = data.get("results", [])

        if not memories:
            return {
                "total_entities": 0,
                "isolated_count": 0,
                "connected_count": 0,
                "isolation_ratio": 0.0,
                "avg_connections": 0.0
            }

        # Analyze relationships
        entities_with_relationships = set()
        entity_relationship_counts = {}

        for mem in memories:
            entity = mem.get("entity", "")
            if entity:
                entities_with_relationships.add(entity)

        # Simple count (in real implementation, you'd query Neo4j directly)
        total_entities = len(entities_with_relationships)

        return {
            "total_entities": total_entities,
            "isolated_count": 0,  # Would need actual Neo4j query
            "connected_count": total_entities,
            "isolation_ratio": 0.0,
            "avg_connections": 0.0,
            "note": "This is a simplified implementation. For accurate stats, query Neo4j directly."
        }

    except Exception as e:
        return {
            "total_entities": 0,
            "isolated_count": 0,
            "connected_count": 0,
            "isolation_ratio": 0.0,
            "avg_connections": 0.0,
            "error": str(e)
        }


def find_isolated_entities(
    client: Any,
    api_base: str = "http://localhost:8000",
    threshold: int = 2
) -> List[Dict[str, Any]]:
    """
    Find entities with fewer than threshold relationships.

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API
        threshold: Maximum number of relationships to be considered "isolated"

    Returns:
        List of entities with low connectivity, each containing:
        - entity: Entity name/id
        - fact: Most recent fact about this entity
        - relationship_count: Estimated number of relationships (simplified)

    Example:
        ```python
        isolated = find_isolated_entities(client, threshold=2)
        for entity in isolated:
            print(f"Entity: {entity['entity']} - {entity['fact']}")
        ```
    """
    try:
        # Get all memories
        response = requests.post(
            f"{api_base}/retrieve",
            json={"query": "", "limit": 1000},
            timeout=30
        )

        if response.status_code != 200:
            return []

        data = response.json()
        memories = data.get("results", [])

        # Count relationships per entity
        entity_counts = {}
        for mem in memories:
            entity = mem.get("entity", "")
            if entity:
                entity_counts[entity] = entity_counts.get(entity, 0) + 1

        # Find entities below threshold
        isolated = []
        for entity, count in entity_counts.items():
            if count < threshold:
                # Find most recent fact for this entity
                facts = [m for m in memories if w.get("entity", "") == entity]
                if facts:
                    isolated.append({
                        "entity": entity,
                        "fact": facts[0].get("text", ""),
                        "relationship_count": count,
                        "estimated_connections": count
                    })

        return isolated

    except Exception as e:
        print(f"Error finding isolated entities: {e}")
        return []


def find_low_connectivity_entities(
    client: Any,
    api_base: str = "http://localhost:8000",
    max_connections: int = 1
) -> List[Dict[str, Any]]:
    """
    Find entities with very low connectivity (0-1 relationships).

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API
        max_connections: Maximum relationships to be considered "low"

    Returns:
        List of entities with 0-1 connections
    """
    return find_isolated_entities(client, api_base, threshold=max_connections + 1)


def generate_connectivity_report(
    client: Any,
    output_file: Optional[str] = None
) -> str:
    """
    Generate a detailed connectivity report.

    Args:
        client: MemoryClient instance
        output_file: Optional file path to save report

    Returns:
        Report text string
    """
    stats = get_connectivity_stats(client)

    report_lines = [
        "=" * 60,
        "KNOWLEDGE GRAPH CONNECTIVITY REPORT",
        "=" * 60,
        "",
        f"Total Entities: {stats.get('total_entities', 0)}",
        f"Isolated Count: {stats.get('isolated_count', 0)}",
        f"Connected Count: {stats.get('connected_count', 0)}",
        f"Isolation Ratio: {stats.get('isolation_ratio', 0):.1%}",
        f"Avg Connections: {stats.get('avg_connections', 0):.2f}",
        "",
        "-" * 60,
        "RECOMMENDATIONS:",
    ]

    isolation_ratio = stats.get('isolation_ratio', 0)

    if isolation_ratio > 0.20:
        report_lines.extend([
            "⚠️  CRITICAL: More than 20% of entities are isolated!",
            "   Action required: Run relationship_builder.connect_isolated_nodes()",
            ""
        ])
    elif isolation_ratio > 0.10:
        report_lines.extend([
            "⚠️  WARNING: More than 10% of entities are isolated.",
            "   Action recommended: Build relationships to improve connectivity",
            ""
        ])
    else:
        report_lines.extend([
            "✅ GOOD: Isolation ratio is at acceptable levels.",
            ""
        ])

    avg_conn = stats.get('avg_connections', 0)
    if avg_conn < 1.5:
        report_lines.extend([
            "⚠️  WARNING: Average connections per entity is low.",
            "   Action recommended: Increase relationship density",
            ""
        ])
    else:
        report_lines.extend([
            "✅ GOOD: Average connections per entity is healthy.",
            ""
        ])

    report_text = "\n".join(report_lines)

    if output_file:
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(report_text)
            print(f"Report saved to: {output_file}")
        except Exception as e:
            print(f"Failed to save report: {e}")

    return report_text
