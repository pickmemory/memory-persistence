"""
Backfill Manager - Fix existing memories by adding missing relationships.

Provides functions to analyze existing memories and establish
connections for those without relationships.
"""

from typing import List, Dict, Any, Optional
import requests


def backfill_memories(
    client: Any,
    api_base: str = "http://localhost:8000",
    similarity_threshold: float = 0.6,
    dry_run: bool = False
) -> Dict[str, Any]:
    """
    Backfill missing relationships for existing memories.

    Analyzes all stored memories and adds relationships to those
    that lack connections, using semantic search to find related entities.

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API
        similarity_threshold: Minimum similarity score (0-1) to establish relationships
        dry_run: If True, only report what would be done without actually storing

    Returns:
        Dictionary with statistics:
        - processed: Number of memories checked
        - updated: Number of memories that received new relationships
        - relationships_added: Total new relationships created
        - unchanged: Number of memories that already had relationships
        - dry_run: True if this was a simulation

    Example:
        ```python
        report = backfill_memories(
            client=client,
            similarity_threshold=0.65,
            dry_run=False
        )
        print(f"Updated {report['updated']} memories "
              f"with {report['relationships_added']} relationships")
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
            return {
                "processed": 0,
                "updated": 0,
                "relationships_added": 0,
                "unchanged": 0,
                "error": "Failed to retrieve memories"
            }

        data = response.json()
        all_memories = data.get("results", [])

        if not all_memories:
            return {
                "processed": 0,
                "updated": 0,
                "relationships_added": 0,
                "unchanged": 0,
                "message": "No memories found"
            }

        processed = 0
        updated = 0
        relationships_added = 0
        unchanged = 0
        results = []

        for memory in all_memories:
            processed += 1
            memory_id = memory.get("memory_id", "")
            entity = memory.get("entity", "")
            text = memory.get("text", "")

            # Skip if already has relationships (check metadata)
            metadata = memory.get("metadata", {})
            existing_rels = metadata.get("relationships", [])

            if existing_rels:
                unchanged += 1
                results.append({
                    "entity": entity,
                    "action": "skipped",
                    "reason": "already has relationships"
                })
                continue

            # Search for related memories
            search_response = requests.post(
                f"{api_base}/retrieve",
                json={"query": text, "limit": 10},
                timeout=30
            )

            if search_response.status_code != 200:
                results.append({
                    "entity": entity,
                    "action": "failed",
                    "reason": "search failed"
                })
                continue

            related = search_response.json().get("results", [])

            # Build relationships based on similarity
            new_relationships = []
            for rel_mem in related:
                score = rel_mem.get("score", 0.0)
                rel_entity = rel_mem.get("entity", "")

                # Skip self and low-similarity matches
                if rel_entity == entity or score < similarity_threshold:
                    continue

                # Determine relationship type
                if score > 0.85:
                    rel_type = "SUPPORTS"
                elif score > 0.70:
                    rel_type = "RELATED_TO"
                else:
                    rel_type = "RELATED_TO"

                new_relationships.append({
                    "type": rel_type,
                    "target": rel_entity,
                    "strength": score
                })

            if not new_relationships:
                unchanged += 1
                results.append({
                    "entity": entity,
                    "action": "skipped",
                    "reason": "no related entities found"
                })
                continue

            if dry_run:
                # Simulate - don't actually store
                relationships_added += len(new_relationships)
                updated += 1
                results.append({
                    "entity": entity,
                    "action": "would_update",
                    "relationships_found": len(new_relationships)
                })
            else:
                # Actually store the backfill memory
                fact_text = f"Backfill: Added {len(new_relationships)} relationships"
                payload = {
                    "entity": entity,
                    "fact": fact_text,
                    "metadata": {
                        "type": "backfill",
                        "original_memory_id": memory_id,
                        "relationships_added": len(new_relationships),
                        "similarity_threshold": similarity_threshold
                    },
                    "relationships": new_relationships
                }

                store_response = requests.post(
                    f"{api_base}/fact",
                    json=payload,
                    timeout=30
                )

                if store_response.status_code == 200:
                    relationships_added += len(new_relationships)
                    updated += 1
                    results.append({
                        "entity": entity,
                        "action": "updated",
                        "relationships_added": len(new_relationships),
                        "status": "success"
                    })
                else:
                    results.append({
                        "entity": entity,
                        "action": "failed",
                        "reason": f"HTTP {store_response.status_code}"
                    })

        return {
            "processed": processed,
            "updated": updated,
            "relationships_added": relationships_added,
            "unchanged": unchanged,
            "dry_run": dry_run,
            "success_rate": f"{updated}/{processed}",
            "results": results
        }

    except Exception as e:
        return {
            "processed": 0,
            "updated": 0,
            "relationships_added": 0,
            "unchanged": 0,
            "error": str(e)
        }


def verify_connections(
    client: Any,
    api_base: str = "http://localhost:8000"
) -> Dict[str, Any]:
    """
    Verify the quality of connections in the knowledge graph.

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API

    Returns:
        Dictionary with quality metrics:
        - avg_connections: Average relationships per entity
        - isolated_after: Count of entities still with 0 connections
        - connection_distribution: Count of entities by connection level
        - total_entities: Total number of entities
    """
    try:
        # Get all memories
        response = requests.post(
            f"{api_base}/retrieve",
            json={"query": "", "limit": 1000},
            timeout=30
        )

        if response.status_code != 200:
            return {
                "avg_connections": 0.0,
                "isolated_after": 0,
                "total_entities": 0,
                "error": "Failed to retrieve memories"
            }

        data = response.json()
        memories = data.get("results", [])

        if not memories:
            return {
                "avg_connections": 0.0,
                "isolated_after": 0,
                "total_entities": 0,
                "message": "No memories found"
            }

        # Count relationships per entity
        entity_counts = {}
        for mem in memories:
            entity = mem.get("entity", "")
            if entity:
                entity_counts[entity] = entity_counts.get(entity, 0) + 1

        # Calculate statistics
        total_entities = len(entity_counts)
        total_relationships = sum(entity_counts.values())

        if total_entities > 0:
            avg_connections = total_relationships / total_entities
        else:
            avg_connections = 0.0

        # Count distribution
        isolated = sum(1 for count in entity_counts.values() if count == 0)
        low_conn = sum(1 for count in entity_counts.values() if 1 <= count <= 2)
        good_conn = sum(1 for count in entity_counts.values() if count > 2)

        return {
            "total_entities": total_entities,
            "avg_connections": round(avg_connections, 2),
            "isolated_after": isolated,
            "connection_distribution": {
                "isolated (0)": isolated,
                "low (1-2)": low_conn,
                "good (3+)": good_conn
            },
            "health_status": "good" if avg_connections >= 2.0 else "needs_improvement" if avg_connections >= 1.0 else "poor"
        }

    except Exception as e:
        return {
            "avg_connections": 0.0,
            "isolated_after": 0,
            "total_entities": 0,
            "error": str(e)
        }


def generate_backfill_report(
    client: Any,
    api_base: str = "http://localhost:8000",
    output_file: Optional[str] = None
) -> str:
    """
    Generate a detailed backfill report.

    Args:
        client: MemoryClient instance
        api_base: Base URL for memory API
        output_file: Optional file path to save report

    Returns:
        Report text string
    """
    # Verify current state
    verification = verify_connections(client, api_base)

    report_lines = [
        "=" * 60,
        "KNOWLEDGE GRAPH BACKFILL REPORT",
        "=" * 60,
        "",
        f"Generated: 2026-02-12",
        "",
        "CURRENT STATE:",
        "-" * 60,
        f"Total Entities: {verification.get('total_entities', 0)}",
        f"Average Connections: {verification.get('avg_connections', 0)}",
        f"Isolated Entities: {verification.get('isolated_after', 0)}",
        "",
        "CONNECTION DISTRIBUTION:",
        dist = verification.get('connection_distribution', {})
        if dist:
            for level, count in dist.items():
                report_lines.append(f"  {level}: {count}")
        "",
        "HEALTH STATUS:",
        health = verification.get('health_status', 'unknown')
        if health == "good":
            report_lines.append("✅ GOOD - Knowledge graph has healthy connectivity")
        elif health == "needs_improvement":
            report_lines.append("⚠️  WARNING - Knowledge graph needs relationship building")
        else:
            report_lines.append("❌ POOR - Knowledge graph has many isolated entities"),
        "",
        "=" * 60,
        "RECOMMENDATIONS:",
        "",
    ]

    # Add recommendations based on state
    avg_conn = verification.get('avg_connections', 0)
    isolated = verification.get('isolated_after', 0)

    if isolated > 50:
        report_lines.extend([
            "⚠️  CRITICAL: More than 50 isolated entities detected!",
            "   Action: Run backfill_memories() with dry_run=False",
            ""
        ])
    elif isolated > 20:
        report_lines.extend([
            "⚠️  WARNING: High number of isolated entities.",
            "   Action: Run connect_isolated_nodes() to fix",
            ""
        ])
    elif avg_conn < 1.5:
        report_lines.extend([
            "⚠️  WARNING: Low average connections per entity.",
            "   Action: Use relationship_builder.create_domain_relationships()",
            ""
        ])
    else:
        report_lines.extend([
            "✅ GOOD: Knowledge graph connectivity is at healthy levels.",
            "   Action: Continue using store_with_auto_connect() for new memories",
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


def analyze_backfill_results(results: Dict[str, Any]) -> str:
    """
    Analyze backfill operation results and generate summary.

    Args:
        results: Results dictionary from backfill_memories()

    Returns:
        Summary text string
    """
    summary_lines = [
        "=" * 60,
        "BACKFILL OPERATION SUMMARY",
        "=" * 60,
        "",
        f"Processed: {results.get('processed', 0)} memories",
        f"Updated: {results.get('updated', 0)} memories",
        f"Relationships Added: {results.get('relationships_added', 0)}",
        f"Unchanged: {results.get('unchanged', 0)} memories",
        f"Success Rate: {results.get('success_rate', '0/0')}",
    ]

    if results.get('dry_run'):
        summary_lines.extend([
            "",
            "⚠️  DRY RUN - No actual changes made",
            "Remove dry_run=False to apply changes"
        ])

    error = results.get('error')
    if error:
        summary_lines.extend([
            "",
            "ERROR OCCURRED:",
            f"  {error}"
        ])

    summary_lines.extend([
        "",
        "=" * 60
    ])

    return "\n".join(summary_lines)
