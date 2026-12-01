from regresscope.graph import DependencyGraph


def sample_packages():
    return [
        {
            "name": "app-lib",
            "version": "1.0",
            "requirements": ["helper-lib>=1.0", "numpy>=1.20"],
        },
        {"name": "helper-lib", "version": "1.2", "requirements": ["numpy>=1.20"]},
        {"name": "numpy", "version": "2.0", "requirements": []},
    ]


def test_direct_dependencies():
    graph = DependencyGraph(sample_packages()).build()

    result = graph.dependencies_of("app-lib")

    assert result == ["helper-lib", "numpy"]


def test_transitive_dependencies():
    graph = DependencyGraph(sample_packages()).build()

    result = graph.dependencies_of("app-lib", transitive=True)

    assert result == ["helper-lib", "numpy"]


def test_transitive_dependents():
    graph = DependencyGraph(sample_packages()).build()

    result = graph.dependents_of("numpy", transitive=True)

    assert result == ["app-lib", "helper-lib"]


def test_missing_dependency():
    packages = [
        {"name": "app-lib", "version": "1.0", "requirements": ["unknown-lib>=1.0"]}
    ]

    graph = DependencyGraph(packages).build()

    assert len(graph.missing) == 1


def test_incompatible_dependency():
    packages = [
        {"name": "app-lib", "version": "1.0", "requirements": ["numpy>=3.0"]},
        {"name": "numpy", "version": "2.0", "requirements": []},
    ]

    graph = DependencyGraph(packages).build()

    assert len(graph.incompatible) == 1


def test_cycle_detection():
    packages = [
        {"name": "package-a", "version": "1.0", "requirements": ["package-b"]},
        {"name": "package-b", "version": "1.0", "requirements": ["package-a"]},
    ]

    graph = DependencyGraph(packages).build()

    assert len(graph.cycles()) == 1
