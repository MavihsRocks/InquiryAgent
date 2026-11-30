from collections import defaultdict, deque


class RelationshipGraph:

    def __init__(self, schema):
        self.schema = schema
        self.graph = defaultdict(list)

        self.build_graph()

    def build_graph(self):
        """
        Build a bidirectional graph from schema relationships.

        Each edge preserves the original FK column mappings.
        """

        for relation in self.schema.get("relationships", []):

            source = relation.get("source_table")
            target = relation.get("target_table")

            if not source or not target:
                continue

            if source not in self.schema.get("tables", {}):
                continue

            if target not in self.schema.get("tables", {}):
                continue

            # Store the relationship in its original direction.
            self.graph[source].append({
                "table": target,
                "relationship": relation,
                "direction": "forward"
            })

            # Store reverse traversal information.
            self.graph[target].append({
                "table": source,
                "relationship": relation,
                "direction": "reverse"
            })

    def _path_semantic_score(self, path):

        bridge_keywords = [
            "bridge",
            "connects",
            "association",
            "associates",
            "disposition",
            "ownership",
            "authorized",
            "relationship between",
            "links"
        ]

        dimension_keywords = [
            "geographical",
            "geographic",
            "district",
            "region",
            "location",
            "residence"
        ]

        score = 0

        for table_name in path[1:-1]:

            description = (
                self.schema["tables"][table_name]
                .get("description", "")
                .lower()
            )

            for keyword in bridge_keywords:
                if keyword in description:
                    score += 2

            for keyword in dimension_keywords:
                if keyword in description:
                    score -= 2

        return score

    def find_shortest_path(self, start, end):
        """
        Find the shortest path using BFS.

        When multiple paths have the same length,
        prefer the path with stronger bridge-table semantics.
        """

        if start not in self.schema["tables"]:
            return None

        if end not in self.schema["tables"]:
            return None

        if start == end:
            return [start]

        queue = deque([[start]])

        shortest_length = None
        candidate_paths = []

        while queue:

            path = queue.popleft()
            current = path[-1]

            # Once shortest paths are found, don't explore
            # longer paths.
            if shortest_length is not None:
                if len(path) > shortest_length:
                    break

            for edge in self.graph[current]:

                neighbor = edge["table"]

                # Prevent cycles.
                if neighbor in path:
                    continue

                new_path = path + [neighbor]

                if neighbor == end:

                    if shortest_length is None:
                        shortest_length = len(new_path)

                    if len(new_path) == shortest_length:
                        candidate_paths.append(new_path)

                else:

                    if shortest_length is None:
                        queue.append(new_path)

                    elif len(new_path) < shortest_length:
                        queue.append(new_path)

        if not candidate_paths:
            return None

        # Rank all equally short paths by business semantics.
        candidate_paths.sort(
            key=lambda path: (
                -self._path_semantic_score(path),
                tuple(path)
            )
        )

        return candidate_paths[0]


    def find_shortest_path2(self, start, end):
        """
        Find the shortest path between two tables using BFS.
        """

        if start not in self.schema["tables"]:
            return None

        if end not in self.schema["tables"]:
            return None

        if start == end:
            return [start]

        queue = deque([[start]])
        visited = {start}

        while queue:

            path = queue.popleft()
            current = path[-1]

            for edge in self.graph[current]:

                neighbor = edge["table"]

                if neighbor in visited:
                    continue

                new_path = path + [neighbor]

                if neighbor == end:
                    return new_path

                visited.add(neighbor)
                queue.append(new_path)

        return None

    def get_path_relationships(self, path):
        """
        Retrieve relationship metadata for each
        consecutive pair of tables in a path.
        """

        relationships = []

        for i in range(len(path) - 1):

            source = path[i]
            target = path[i + 1]

            matching_edges = [
                edge
                for edge in self.graph[source]
                if edge["table"] == target
            ]

            if not matching_edges:
                continue

            edge = matching_edges[0]

            relationships.append({
                "source_table": source,
                "target_table": target,
                "relationship": edge["relationship"],
                "direction": edge["direction"]
            })

        return relationships

    def expand_tables(self, selected_tables):
        """
        Connect all selected tables by finding
        shortest paths and including intermediate tables.
        """

        selected_tables = list(dict.fromkeys(selected_tables))

        if not selected_tables:
            return [], []

        # Validate selected table names.
        for table in selected_tables:
            if table not in self.schema["tables"]:
                raise ValueError(
                    f"Unknown table in schema retrieval: {table}"
                )

        expanded_tables = set(selected_tables)
        expanded_relationships = []

        # Use the first selected table as the anchor.
        anchor = selected_tables[0]

        for target in selected_tables[1:]:

            path = self.find_shortest_path(anchor, target)

            if path is None:
                raise ValueError(
                    f"No relationship path found between "
                    f"{anchor} and {target}"
                )

            expanded_tables.update(path)

            path_relationships = self.get_path_relationships(path)

            expanded_relationships.extend(path_relationships)

        # Remove duplicate relationships while preserving order.
        unique_relationships = []
        seen = set()

        for item in expanded_relationships:

            relation = item["relationship"]

            key = (
                relation.get("constraint_name"),
                item["source_table"],
                item["target_table"]
            )

            if key not in seen:
                seen.add(key)
                unique_relationships.append(item)

        return (
            sorted(expanded_tables),
            unique_relationships
        )

    @staticmethod
    def format_join_conditions(relationships):
        """
        Generate JOIN predicates in the traversal direction.
        Composite FK relationships are supported.
        """

        conditions = []

        for item in relationships:

            relation = item["relationship"]

            source = relation["source_table"]
            target = relation["target_table"]

            source_columns = relation["source_columns"]
            target_columns = relation["target_columns"]

            if len(source_columns) != len(target_columns):
                raise ValueError(
                    f"Invalid FK column mapping: "
                    f"{source} -> {target}"
                )

            if not source_columns:
                raise ValueError(
                    f"Empty FK column mapping: {source} -> {target}"
                )

            predicates = []

            for source_col, target_col in zip(
                source_columns,
                target_columns
            ):

                if item["direction"] == "forward":

                    predicates.append(
                        f"{source}.{source_col} = "
                        f"{target}.{target_col}"
                    )

                else:

                    predicates.append(
                        f"{target}.{target_col} = "
                        f"{source}.{source_col}"
                    )

            # conditions.append({
            #     "left_table": item["source_table"],
            #     "right_table": item["target_table"],
            #     "condition": " AND ".join(predicates),
            #     "constraint_name": relation.get("constraint_name")
            # })
            conditions.append({
                "left_table": item["source_table"],
                "right_table": item["target_table"],
                "condition": " AND ".join(predicates),
                "constraint_name": relation.get("constraint_name"),
                "relationship": relation
            })

        return conditions

    def get_expanded_schema(self, selected_tables):

        tables, relationships = self.expand_tables(
            selected_tables
        )

        join_conditions = self.format_join_conditions(
            relationships
        )

        return {
            "tables": tables,
            "relationships": relationships,
            "join_conditions": join_conditions
        }


def _path_semantic_score(self, path):
    """
    Rank equally short paths using intermediate table descriptions.

    Higher score = more likely to represent a meaningful
    business relationship.
    """

    bridge_keywords = [
        "bridge",
        "connects",
        "association",
        "associates",
        "disposition",
        "ownership",
        "authorized",
        "relationship between",
        "links"
    ]

    dimension_keywords = [
        "geographical",
        "geographic",
        "district",
        "region",
        "location",
        "residence"
    ]

    score = 0

    # Only intermediate tables influence the score.
    for table_name in path[1:-1]:

        description = (
            self.schema["tables"][table_name]
            .get("description", "")
            .lower()
        )

        for keyword in bridge_keywords:
            if keyword in description:
                score += 2

        for keyword in dimension_keywords:
            if keyword in description:
                score -= 2

    return score


