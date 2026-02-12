# Memory Persistence Skill 优化计划

## 当前问题

1. **缺少记忆间的关联关系**
   - 已存在的记忆没有与其他记忆建立 `relatedMemoryIds` 关联
   - 没有自动发现和建立记忆关系的机制
   - 依赖手动指定，容易遗漏

2. **API 设计不完整**
   - 部分存储方法（`store_vulnerability`, `store_code_smell`, `store_business_rule`）不支持 `relationships` 参数
   - 没有自动建立关联的选项

## 优化方案

### 1. 增强 client.py

#### 1.1 所有存储方法支持 relationships

```python
def store_vulnerability(
    self,
    session_id: str,
    entity: str,
    vulnerability: str,
    severity: str = "medium",
    line: Optional[int] = None,
    cwe: Optional[str] = None,
    file_path: Optional[str] = None,
    relationships: Optional[List[Dict[str, str]]] = None  # 新增
) -> MemoryStoreResult:
    """..."""
    metadata = {"severity": severity}
    # ... 其他代码 ...

    return self.store(
        session_id=session_id,
        entity=entity,
        fact=f"Security issue: {vulnerability}",
        memory_type="security",
        relationships=relationships,  # 添加此参数
        metadata=metadata
    )
```

#### 1.2 添加自动关联功能

```python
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
    存储记忆并自动建立与相关记忆的关联。

    Args:
        auto_connect: 是否自动搜索并关联相关记忆
        similarity_threshold: 相似度阈值，高于此值建立 SUPPORTS 关系
        relationships: 手动指定的关联（会与自动发现的合并）
    """
    # 1. 先存储记忆
    result = self.store(session_id, entity, fact, memory_type, relationships, metadata)

    if not result.success or not auto_connect:
        return result

    # 2. 搜索相关记忆
    related_memories = self.retrieve(fact, limit=10)

    # 3. 建立关联
    new_relationships = relationships or []
    for mem in related_memories:
        if mem.score >= similarity_threshold and mem.memory_id != result.memory_id:
            # 在实际 API 中，这里应该调用更新关联的端点
            new_relationships.append({
                "memory_id": mem.memory_id,
                "type": "SUPPORTS" if mem.score > 0.8 else "RELATED_TO",
                "strength": mem.score
            })

    # 4. 更新记忆的关联关系
    # （需要 API 支持更新记忆的关联）
    result.metadata = {"auto_connected": len(new_relationships)}
    return result
```

#### 1.3 添加记忆更新方法

```python
def update_relationships(
    self,
    memory_id: str,
    relationships: List[Dict[str, str]]
) -> bool:
    """
    更新现有记忆的关联关系。

    Args:
        memory_id: 要更新的记忆 ID
        relationships: 要添加的关联列表

    Returns:
        是否更新成功
    """
    # 需要后端 API 支持 PUT /fact/{memory_id}/relationships
    pass
```

### 2. 优化 skill.md 文档

#### 2.1 强制要求建立关联的示例

所有存储示例都应该包含关联关系：

```markdown
**❌ 不推荐 - 缺少关联**
```python
store_vulnerability(
    session_id=session_id,
    entity="AuthController.cs:142",
    vulnerability="SQL injection vulnerability",
    severity="critical"
)
```

**✅ 推荐 - 包含关联**
```python
# 先搜索相关记忆
existing = retrieve_memories("AuthController authentication")

# 建立关联
store_vulnerability(
    session_id=session_id,
    entity="AuthController.cs:142",
    vulnerability="SQL injection vulnerability - user input directly concatenated",
    severity="critical",
    line=142,
    cwe="CWE-89",
    relationships=[
        {"memory_id": existing[0].memory_id, "type": "EXTENDS", "reason": "Same authentication flow"}
    ]
)
```
```

#### 2.2 新增"自动关联"最佳实践部分

```markdown
### 自动建立记忆关联

**最佳实践：每次存储记忆时都应该搜索相关记忆并建立关联**

```python
from memory_persistence import MemoryClient

client = MemoryClient()

def store_with_context(session_id: str, entity: str, fact: str, memory_type: str):
    """存储记忆时自动建立关联"""
    # 1. 搜索相关记忆
    related = client.retrieve(fact, limit=5)

    # 2. 构建关联关系
    relationships = []
    for mem in related:
        if mem.score > 0.8:
            relationships.append({
                "memory_id": mem.memory_id,
                "type": "SUPPORTS",
                "strength": mem.score
            })
        elif mem.score > 0.5:
            relationships.append({
                "memory_id": mem.memory_id,
                "type": "RELATED_TO",
                "strength": mem.score
            })

    # 3. 存储记忆（包含关联）
    client.store(
        session_id=session_id,
        entity=entity,
        fact=fact,
        memory_type=memory_type,
        relationships=relationships
    )

    # 4. 记录建立的关联
    print(f"Stored memory with {len(relationships)} connections")
```
```

### 3. 添加批量更新现有记忆的脚本

```python
def backfill_relationships():
    """
    为现有记忆补充缺失的关联关系。

    这个脚本应该定期运行，为没有建立关联的记忆补充关系。
    """
    client = MemoryClient()

    # 获取所有记忆
    all_memories = client.retrieve("", limit=1000)  # 需要API支持

    updated_count = 0
    for memory in all_memories:
        # 检查是否有关联
        if not memory.get("relationships"):
            # 搜索相关记忆
            related = client.retrieve(memory["text"], limit=10)

            # 建立关联
            relationships = []
            for mem in related[:5]:  # 只关联前5个
                if mem.score > 0.5:
                    relationships.append({
                        "memory_id": mem.memory_id,
                        "type": "RELATED_TO",
                        "strength": mem.score
                    })

            # 更新记忆
            if relationships:
                client.update_relationships(memory["memory_id"], relationships)
                updated_count += 1

    print(f"Updated {updated_count} memories with relationships")
```

## 实施步骤

### 阶段 1: API 改进（需要后端支持）

1. 添加 `PUT /fact/{memory_id}/relationships` 端点
2. 添加 `GET /fact/{memory_id}/relationships` 端点
3. 修改 `POST /fact` 端点，支持在创建时指定 `relatedMemoryIds`

### 阶段 2: Client 改进

1. 修改 `store_vulnerability`, `store_code_smell`, `store_business_rule` 方法，添加 `relationships` 参数
2. 实现 `store_with_auto_connect()` 方法
3. 实现 `update_relationships()` 方法
4. 添加 `backfill_relationships()` 脚本

### 阶段 3: 文档和示例更新

1. 更新 skill.md，所有示例都包含 `relationships`
2. 添加"自动关联"最佳实践章节
3. 添加"补充现有记忆关联"的指南

### 阶段 4: Agent 行为优化

在使用此 skill 的 agents 中：

1. **存储前检查**：存储任何记忆前，先搜索相关记忆
2. **强制关联**：对于相似度 > 0.5 的记忆，必须建立关联
3. **双向关联**：建立记忆 A → 记忆 B 的关联时，也建立 B → A
4. **定期审查**：定期运行 backfill 脚本补充遗漏的关联

## 优先级

| 优先级 | 任务 | 复杂度 | 影响 |
|--------|------|--------|------|
| P0 | 添加自动关联最佳实践文档 | 低 | 高 |
| P1 | 修改所有 store 方法支持 relationships | 低 | 中 |
| P2 | 实现 store_with_auto_connect() | 中 | 高 |
| P3 | 后端 API 支持更新关联 | 高 | 高 |
| P4 | 实现 backfill_relationships() | 中 | 中 |

## 成功指标

- 90% 的新记忆都建立了至少一个关联关系
- 现有记忆的 70% 补充了关联关系
- 记忆检索的召回率提升 30%
- Agent 间的协作效率提升

## 注意事项

1. **性能考虑**：自动关联会增加 API 调用次数，需要考虑性能优化
2. **关联质量**：相似度阈值需要根据实际情况调整
3. **循环引用**：需要检测并避免循环关联
4. **双向关联**：建立关联时应该同时建立双向关系
5. **关联类型**：根据相似度和上下文智能选择关联类型
