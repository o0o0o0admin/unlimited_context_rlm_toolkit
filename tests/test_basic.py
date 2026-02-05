"""Basic tests for RLM Toolkit."""

import sys
import os

# Add parent to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def test_imports():
    """Test that all modules can be imported."""
    print("Testing imports...")

    try:
        from rlm_toolkit import (
            RLMCore,
            RLMFusionCore,
            ResultValidator,
            RecoveryManager,
            ProgressTracker,
            SemanticChunker,
            VectorSearch,
            TemporalAnalyzer,
            analyze,
            chunk,
            track,
        )

        print("✓ All core imports successful")
        return True
    except Exception as e:
        print(f"✗ Import failed: {e}")
        return False


def test_chunking():
    """Test chunking functionality."""
    print("\nTesting chunking...")

    from rlm_toolkit import chunk

    # Create test content
    content = "\n\n".join([f"Paragraph {i}: " + "word " * 50 for i in range(10)])

    # Chunk it
    chunks = chunk(content, size=500, overlap=50)

    print(f"✓ Created {len(chunks)} chunks")
    print(f"  Total content: {len(content):,} chars")
    print(f"  Average chunk: {sum(c.size for c in chunks) // len(chunks):,} chars")

    return len(chunks) > 0


def test_validation():
    """Test validation functionality."""
    print("\nTesting validation...")

    from rlm_toolkit import ResultValidator

    validator = ResultValidator()

    # Test valid result
    valid_result = {
        "findings": [{"text": "found something", "match": "found"}],
        "analysis": "Good analysis",
        "summary": "Summary here",
        "confidence": 0.9,
    }

    validation = validator.validate(valid_result, chunk_content="found something here")

    print(f"✓ Validation: {validation.recommendation}")
    print(f"  Quality score: {validation.quality_score}")
    print(f"  Valid: {validation.is_valid}")

    return validation.is_valid


def test_progress():
    """Test progress tracking."""
    print("\nTesting progress tracking...")

    from rlm_toolkit import track

    # Create tracker (don't render to avoid stdout issues)
    tracker = track(total=10, description="Testing")

    # Simulate work
    for i in range(10):
        tracker.increment()

    print(f"✓ Progress: {tracker.completed}/{tracker.total}")
    print(f"  Elapsed: {tracker.get_elapsed():.2f}s")

    return tracker.completed == 10


def test_analyze():
    """Test auto-analysis."""
    print("\nTesting auto-analysis...")

    from rlm_toolkit import analyze

    # Create small test file
    test_content = "This is a small test file with some content. " * 100
    test_file = "/tmp/test_rlm.txt"

    with open(test_file, "w") as f:
        f.write(test_content)

    # Analyze it
    result = analyze(test_file, "test query", verbose=False)

    print(f"✓ Analysis complete")
    print(f"  Used RLM: {result.used_rlm}")
    print(f"  Content type: {result.content_type}")
    print(f"  Chunks: {result.chunks_analyzed}")

    # Cleanup
    os.remove(test_file)

    return result.chunks_analyzed > 0


def test_version():
    """Test version info."""
    print("\nTesting version info...")

    from rlm_toolkit import get_version, info

    version = get_version()
    info_dict = info()

    print(f"✓ Version: {version}")
    print(f"  Features: {len(info_dict['features'])}")
    print(f"  Modules: {len(info_dict['modules'])}")

    return version == "3.0.0"


def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("RLM Toolkit Test Suite")
    print("=" * 60)

    tests = [
        ("Imports", test_imports),
        ("Chunking", test_chunking),
        ("Validation", test_validation),
        ("Progress", test_progress),
        ("Analysis", test_analyze),
        ("Version", test_version),
    ]

    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, success))
        except Exception as e:
            print(f"✗ {name} failed with exception: {e}")
            results.append((name, False))

    # Summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)

    passed = sum(1 for _, success in results if success)
    total = len(results)

    for name, success in results:
        status = "✓ PASS" if success else "✗ FAIL"
        print(f"{status}: {name}")

    print(f"\nTotal: {passed}/{total} passed")

    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
