import logging
from collections import defaultdict, deque
from importlib.metadata import distributions

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

logger = logging.getLogger(__name__)


class DependencyGraph:
    def __init__(self, installed_packages=None):
        self.installed_packages = installed_packages
        self.nodes = {}
        self.edges = []
        self.missing = []
        self.incompatible = []

    @classmethod
    def from_environment(cls):
        packages = []

        for dist in distributions():
            name = dist.metadata.get("Name")

            if not name:
                continue

            packages.append(
                {
                    "name": name,
                    "version": dist.version,
                    "requirements": dist.metadata.get_all("Requires-Dist") or [],
                }
            )

        return cls(packages)

    def build(self):
        self.nodes = {}
        self.edges = []
        self.missing = []
        self.incompatible = []

        if self.installed_packages is None:
            self.installed_packages = []

        for package in self.installed_packages:
            key = canonicalize_name(package["name"])

            self.nodes[key] = {"name": package["name"], "version": package["version"]}

        for package in self.installed_packages:
            parent = canonicalize_name(package["name"])

            for raw_requirement in package.get("requirements", []):
                try:
                    requirement = Requirement(raw_requirement)
                except Exception:
                    logger.warning(
                        "Skipping unparseable requirement %r of %s",
                        raw_requirement,
                        parent,
                    )
                    continue

                # First version: evaluate default environment markers.
                if requirement.marker and not requirement.marker.evaluate():
                    continue

                child = canonicalize_name(requirement.name)

                if child not in self.nodes:
                    self.missing.append(
                        {"parent": parent, "requirement": str(requirement)}
                    )
                    continue

                installed_version = self.nodes[child]["version"]

                if requirement.specifier and not requirement.specifier.contains(
                    installed_version, prereleases=True
                ):
                    self.incompatible.append(
                        {
                            "parent": parent,
                            "dependency": child,
                            "required": str(requirement.specifier),
                            "installed": installed_version,
                        }
                    )

                self.edges.append(
                    {"source": parent, "target": child, "requirement": str(requirement)}
                )

        self.edges.sort(key=lambda edge: (edge["source"], edge["target"]))

        return self

    def dependencies_of(self, package_name, transitive=False):
        package = canonicalize_name(package_name)

        adjacency = defaultdict(set)

        for edge in self.edges:
            adjacency[edge["source"]].add(edge["target"])

        if not transitive:
            return sorted(adjacency[package])

        visited = set()
        queue = deque(adjacency[package])

        while queue:
            current = queue.popleft()

            if current in visited:
                continue

            visited.add(current)

            for child in adjacency[current]:
                if child not in visited:
                    queue.append(child)

        return sorted(visited)

    def dependents_of(self, package_name, transitive=False):
        package = canonicalize_name(package_name)

        reverse = defaultdict(set)

        for edge in self.edges:
            reverse[edge["target"]].add(edge["source"])

        if not transitive:
            return sorted(reverse[package])

        visited = set()
        queue = deque(reverse[package])

        while queue:
            current = queue.popleft()

            if current in visited:
                continue

            visited.add(current)

            for parent in reverse[current]:
                if parent not in visited:
                    queue.append(parent)

        return sorted(visited)

    def cycles(self):
        adjacency = defaultdict(list)

        for edge in self.edges:
            adjacency[edge["source"]].append(edge["target"])

        visiting = set()
        visited = set()
        found = []

        def visit(node, path):
            if node in visiting:
                start = path.index(node)
                found.append(path[start:] + [node])
                return

            if node in visited:
                return

            visiting.add(node)

            for child in adjacency[node]:
                visit(child, path + [child])

            visiting.remove(node)
            visited.add(node)

        for node in sorted(self.nodes):
            visit(node, [node])

        return found

    def to_dict(self):
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "missing": self.missing,
            "incompatible": self.incompatible,
            "cycles": self.cycles(),
        }
