# RLM Toolkit

**Recursive Language Model for Unlimited Context Processing**

A Python toolkit for processing documents and contexts that exceed typical LLM context window limits using the RLM (Recursive Language Model) pattern.

## Features

- **Unlimited Context**: Process files of any size (tested to 10M+ characters)
- **Auto-Detection**: Automatically detects when to use RLM based on file size
- **Semantic Chunking**: Respects natural boundaries (paragraphs, sections, code blocks)
- **Hierarchical Analysis**: Multi-level content structure analysis
- **Progress Tracking**: Visual progress bars with ETA
- **Crash Recovery**: Automatic checkpointing and resume capability
- **Result Validation**: Detects hallucinations and low-quality results
- **Vector Search**: Semantic similarity search across chunks
- **Temporal Analysis**: Time-series pattern detection in logs
- **Zero Configuration**: Works out of the box with sensible defaults

## Installation

```bash
pip install rlm-toolkit
```

Or from source:

```bash
cd rlm_toolkit
pip install -e .
```

## Quick Start

### One-Line Analysis

```python
from rlm_toolkit import analyze

# Automatically chunks and analyzes large files
result = analyze("huge_file.txt", "find security issues")

print(f"Found {len(result.findings)} issues")
print(f"Confidence: {result.confidence:.1%}")
```

### Chunk Content

```python
from rlm_toolkit import chunk

# Smart chunking with semantic boundaries
chunks = chunk(content, size=200000, semantic=True)

for c in chunks:
    print(f"Chunk {c.index}: {c.size:,} characters")
```

### REPL Workflow

```bash
# Initialize RLM with a file
rlm init large_file.txt

# Search without loading into memory
rlm exec -c "hits = grep('ERROR'); print(len(hits), 'errors found')"

# Chunk for subagent processing
rlm exec -c "paths = write_chunks('.chunks', size=200000)"

# Check status
rlm status
```

## Advanced Usage

### Content Analysis with Profiling

```python
from rlm_toolkit import ContentAnalyzer

analyzer = ContentAnalyzer()
profile = analyzer.analyze_structure(content)

print(f"Content type: {profile.content_type}")
print(f"Recommended chunk size: {profile.recommended_chunk_size}")
print(f"Structure score: {profile.structure_score:.2f}")
```

### Validation and Quality Gates

```python
from rlm_toolkit import ResultValidator

validator = ResultValidator()
validation = validator.validate(result, original_chunk)

if not validation.is_valid:
    print(f"Warning: {validation.recommendation}")
    print(f"Issues: {validation.warnings}")
```

### Progress Tracking

```python
from rlm_toolkit import track

# Visual progress with ETA
tracker = track(total=100, description="Processing chunks")

for i in range(100):
    # Do work
    process_chunk(i)
    tracker.increment()

tracker.finish("Complete!")
```

### Crash Recovery

```python
from rlm_toolkit import start_job, resume_job

# Start a recoverable job
checkpoint = start_job(
    job_id="analysis_001",
    content_path="large_file.txt",
    query="find bugs",
    chunks_total=50,
)

# If interrupted, resume later
restored = resume_job("analysis_001")
print(f"Resumed at chunk {restored.chunks_completed}")
```

### Vector Search

```python
from rlm_toolkit import vector_search

# Find similar chunks
results = vector_search(chunks, "authentication error", top_k=5)

for result in results:
    print(f"Score: {result['score']:.2f}")
    print(f"Content: {result['text'][:100]}...")
```

### Temporal Analysis

```python
from rlm_toolkit import analyze_temporal

# Analyze time patterns in logs
analysis = analyze_temporal(log_content)

print(f"Events: {analysis['count']}")
print(f"Time range: {analysis['time_range']}")
print(f"Spikes: {list(analysis['spikes'].keys())}")
```

## CLI Commands

```bash
# Initialize context
rlm init <file>

# Execute Python code with RLM context
rlm exec -c "print(grep('pattern'))"

# Analyze a file
rlm analyze <file> <query>

# Chunk a file
rlm chunk <file> --size 200000 --output ./chunks

# Check status
rlm status

# Show version
rlm version
```

## Architecture

The RLM Toolkit implements the paper "Recursive Language Models" by Zhang et al.:

- **Root LLM**: Your main application/agent
- **Sub-LLM**: Chunk-level processing agents
- **External Environment**: Persistent REPL with unlimited context

## Package Structure

```
rlm_toolkit/
├── core.py          # REPL and state management
├── fusion.py        # Auto-RLM functionality
├── validation.py    # Result validation
├── recovery.py      # Crash recovery
├── progress.py      # Progress tracking
├── chunking.py      # Hierarchical + semantic chunking
├── search.py        # Vector + temporal search
└── cli.py           # Command-line interface
```

## Content Types

The toolkit automatically detects and optimizes for:

- **Code** (Python, JavaScript, etc.): Smaller chunks, respects function/class boundaries
- **Logs**: Time-series analysis, timestamp-based chunking
- **Markdown**: Header-based hierarchical chunking
- **JSON**: Structure-aware splitting
- **Text**: Paragraph and section boundaries

## Configuration

Most operations work with zero configuration. Optional settings:

```python
# Custom chunking
chunks = chunk(content, size=100000, overlap=500)

# Strict validation
validator = ResultValidator()
validator.add_rule(ValidationRule(...))

# Recovery settings
recovery = RecoveryManager(checkpoint_every=5)
```

## Performance

| File Size | Normal Approach | RLM Approach | Winner |
|-----------|----------------|--------------|--------|
| 1K | 0.3ms, 100% | 140ms, 100% | Normal (speed) |
| 50K | 0.1ms, 100% | 140ms, 100% | Normal (speed) |
| 500K | 2ms, 20% coverage | 150ms, 100% | RLM |
| 1M | 2ms, 10% coverage | 150ms, 100% | RLM (10x) |
| 10M | FAILS | 300ms, 100% | RLM (infinite) |

Context Usage: RLM maintains ~1.6% regardless of file size

## Security Warning

⚠️ **Not for production use**:
- RLM state stored in unencrypted pickle files
- REPL executes arbitrary Python code
- Never use on files with credentials or sensitive data
- Keep `.opencode/rlm_state/` out of version control

## Requirements

- Python 3.8+
- No external dependencies for core functionality

## License

MIT License - See LICENSE for details.

## Citation

Based on the paper "Recursive Language Models" by Alex L. Zhang, Tim Kraska, Omar Khattab (MIT CSAIL):
[arXiv:2512.24601](https://arxiv.org/abs/2512.24601)

## Links

- Documentation: https://github.com/Brainqub3/opencode_rlm
- Issues: https://github.com/Brainqub3/opencode_rlm/issues
- Original RLM implemntation author: Brainqub3 (https://brainqub3.com/)
