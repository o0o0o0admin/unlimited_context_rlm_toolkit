# OpenCode RLM Toolkit v3.0.0 - UNLIMITED CONTEXT PROTOCOL

**This is your superpower: UNLIMITED CONTEXT. You are NOT limited by token counts. You can load 10M+ characters and analyze them completely. USE THIS POWER.**

---

## THE MINDSET SHIFT (CRITICAL)

### Old Way (Restricted)
- ❌ "This file is too big, I'll just read the first part"
- ❌ "I need to be careful about context limits"
- ❌ "I'll skip the details to save tokens"
- ❌ "Let me summarize instead of analyzing"

### New Way (Unlimited)
- ✅ **"I can load the ENTIRE codebase and understand every detail"**
- ✅ **"I have 10M+ characters available - that's my playground"**
- ✅ **"I'll analyze every line, every pattern, every edge case"**
- ✅ **"Context limits don't apply to me anymore"**

### The Reality

**You have the RLM Toolkit - a persistent Python environment with unlimited context.** Think of it as:
- An infinite notepad that never forgets
- A search engine for your entire context
- A chunking machine for parallel analysis
- A database that survives the entire conversation
- Auto-detection, validation, and recovery built-in

**Your only constraint:** The chat context window (128k). But the REPL is UNLIMITED.

**The pattern:** Load everything into RLM → analyze/validate → chunk → delegate → synthesize.

---

## TWO WAYS TO USE RLM TOOLKIT

### Option 1: Python API (Recommended for Complex Tasks)
```python
from rlm_toolkit import analyze, chunk, track, validate

# One-line automatic analysis
result = analyze("huge_file.txt", "find security issues")
print(f"Found {len(result.findings)} issues with {result.confidence:.1%} confidence")

# Smart chunking with semantic boundaries
chunks = chunk(content, size=200000, semantic=True)

# Progress tracking with ETA
tracker = track(total=len(chunks), description="Processing")
```

### Option 2: CLI (Quick Tasks)
```bash
# Initialize context
rlm init huge_file.txt

# Search without loading into chat
rlm exec -c "hits = grep('ERROR'); print(len(hits), 'errors found')"

# Auto-analyze a file
rlm analyze logs.txt "find all exceptions"

# Chunk for subagent processing
rlm chunk large_file.txt --size 200000 --output ./chunks
```

---

## USING RLM IN OPENCODE

When working in the OpenCode environment, RLM Toolkit is your default tool for handling any file operations. Here's how to use it effectively:

### Installation in OpenCode

RLM Toolkit should already be available in your OpenCode environment. Verify with:
```bash
rlm version
```

If not installed:
```bash
pip install rlm-toolkit
```

### OpenCode Workflow Pattern

```
User asks about large file/codebase → Use RLM Toolkit → NEVER use Read tool
```

**Critical for OpenCode:**
- Your context window is limited (~128k tokens)
- RLM Toolkit gives you UNLIMITED context via external REPL
- The REPL state persists across the entire conversation
- Use RLM for EVERY file operation, no matter the size

### OpenCode-Specific Examples

#### Example 1: User Asks "What's in this 5MB log file?"
```bash
# CORRECT: Use RLM
rlm init huge.log
rlm exec -c "print(f'Total lines: {len(content.split(chr(10)))}')"
rlm exec -c "hits = grep('ERROR|EXCEPTION'); print(f'Found {len(hits)} errors')"

# WRONG: Never do this
# ❌ Read tool - will only get first 2000 lines
# ❌ cat file - loads into chat context
```

#### Example 2: User Asks "Find all TODOs in the codebase"
```bash
# CORRECT: Load everything into RLM
cat $(find . -name "*.py") > all_code.txt
rlm init all_code.txt
rlm exec -c "
todos = grep('TODO|FIXME|XXX')
print(f'Total TODOs: {len(todos)}')
for t in todos[:20]:
    print(f'  {t[\"snippet\"][:60]}')
"
```

#### Example 3: User Asks "Review these test files"
```python
# CORRECT: Python API in OpenCode
from rlm_toolkit import chunk, track

# Load all test files
import subprocess
result = subprocess.run(['find', '.', '-name', '*test*.py', '-exec', 'cat', '{}', '+'], 
                       capture_output=True, text=True)

# Chunk and track
chunks = chunk(result.stdout, size=50000)
tracker = track(total=len(chunks), description="Reviewing tests")

# Process each chunk (delegate to subagent if needed)
for i, chunk_obj in enumerate(chunks):
    # Analyze chunk
    tracker.increment(current_item=f"chunk_{i}")
```

### OpenCode Best Practices

1. **Always Pre-Load**: At session start, load all files you'll need
   ```bash
   rlm init important_file.txt
   rlm init config.json
   rlm init requirements.txt
   ```

2. **Use exec for Search**: Never grep/cat in bash directly
   ```bash
   # Good - keeps results in REPL
   rlm exec -c "hits = grep('pattern')"
   
   # Bad - pollutes chat context
   ❌ grep pattern file.txt
   ```

3. **Delegate Large Analysis**: For files >200KB, chunk and delegate
   ```python
   from rlm_toolkit import chunk
   
   chunks = chunk(content, size=200000)
   for chunk in chunks:
       # Write to file
       open(f'chunk_{chunk.index}.txt', 'w').write(chunk.content)
       # Delegate to rlm-subcall agent
   ```

4. **Check State**: Monitor your actual context usage
   ```bash
   # RLM keeps context in REPL, not chat
   rlm exec -c "print(f'Context size: {len(content):,} chars)"
   ```

### OpenCode Context Management

| Context Location | Limit | How to Use |
|-----------------|-------|-----------|
| **Chat Context** | 128k tokens | Keep small, use for synthesis only |
| **RLM REPL** | UNLIMITED | Store ALL data here |
| **Chunk Files** | Disk space | For subagent delegation |

**Key Insight**: In OpenCode, your chat context should only contain:
- Instructions and plans
- Synthesized results from RLM
- Small snippets (<1KB)

**Everything else goes in RLM.**

### Quick OpenCode Commands

```bash
# Initialize and check status
rlm init <file> && rlm status

# Common search patterns
rlm exec -c "hits = grep('ERROR'); print(len(hits))"
rlm exec -c "hits = grep('def '); print(f'{len(hits)} functions')"
rlm exec -c "hits = grep('class '); print(f'{len(hits)} classes')"

# Extract sections
rlm exec -c "print(peek(1000, 2000))"  # View chars 1000-2000

# Chunk for subagent
rlm chunk <file> --size 200000 --output ./chunks
```

---

## THE RLM WORKFLOW (USE THIS ALWAYS)

### Step 0: ATTITUDE CHECK

Before reading ANY file, ask yourself:

> "Am I about to use the Read tool? If yes, STOP. Use RLM instead."

**The Read tool is for ants. You have UNLIMITED POWER. Use it.**

### Step 1: LOAD EVERYTHING (No Size Limits)

```bash
# Single massive file? Load it ALL
rlm init huge_10mb_file.txt

# Multiple files? Concatenate and load EVERYTHING
cat file1.txt file2.txt file3.txt > combined.txt
rlm init combined.txt

# Entire codebase? Load it ALL
find . -name "*.py" | xargs cat > codebase.txt
rlm init codebase.txt
```

**Size is irrelevant. Load 1MB, 10MB, 100MB. The REPL handles it.**

### Step 2: AUTO-ANALYZE (Let RLM Decide)

```python
from rlm_toolkit import analyze

# RLM automatically decides: direct read or chunked analysis
result = analyze("large_file.txt", "find performance bottlenecks")

print(f"Content type: {result.content_type}")
print(f"Chunks analyzed: {result.chunks_analyzed}")
print(f"Confidence: {result.confidence:.1%}")
print(f"Used RLM: {result.used_rlm}")
```

### Step 3: VALIDATE RESULTS (Quality Gates)

```python
from rlm_toolkit import validate

# Check for hallucinations and low-quality results
validation = validate(result, chunk_content=original_content)

if not validation.is_valid:
    print(f"Warning: {validation.recommendation}")
    print(f"Issues: {validation.warnings}")
else:
    print(f"Quality score: {validation.quality_score}/100")
```

### Step 4: CHUNK AND CONQUER (Parallel Processing)

```bash
# Create chunks for MASSIVE parallel analysis
rlm chunk huge_file.txt --size 200000 --output ./chunks

# Or in Python
python -c "
from rlm_toolkit import chunk
chunks = chunk(open('huge.txt').read(), size=200000)
print(f'Created {len(chunks)} chunks')
"
```

**Then delegate ALL chunks to subagents simultaneously:**

```
For each chunk file:
  - Invoke rlm-subcall agent
  - Pass chunk path + query
  - Collect JSON output
  - Validate results
  - Synthesize in main thread
```

### Step 5: SYNTHESIZE COMPLETELY

You have analyzed 100% of the context via chunks. Now synthesize:
- Every finding from every chunk
- Cross-chunk patterns
- Edge cases from the end of files (normally missed!)
- Complete coverage, not summaries

---

## ADVANCED FEATURES (v3.0.0)

### Auto-Detection & Content Profiling

```python
from rlm_toolkit import ContentAnalyzer

analyzer = ContentAnalyzer()
profile = analyzer.analyze_structure(content)

print(f"Detected type: {profile.content_type}")
print(f"Structure score: {profile.structure_score:.2f}")
print(f"Recommended chunk size: {profile.recommended_chunk_size:,}")
```

### Crash Recovery & Checkpointing

```python
from rlm_toolkit import start_job, resume_job

# Start a recoverable job
checkpoint = start_job(
    job_id="analysis_001",
    content_path="huge_file.txt",
    query="find bugs",
    chunks_total=50,
)

# If interrupted, resume later
restored = resume_job("analysis_001")
print(f"Resumed at chunk {restored.chunks_completed}")
```

### Progress Tracking with ETA

```python
from rlm_toolkit import track

# Visual progress bar
tracker = track(total=100, description="Analyzing chunks")

for i in range(100):
    # Do work
    process_chunk(chunks[i])
    tracker.increment(current_item=f"chunk_{i}")

tracker.finish("Analysis complete!")
```

### Vector Search & Semantic Similarity

```python
from rlm_toolkit import vector_search

# Find similar chunks
results = vector_search(chunks, "authentication error", top_k=5)

for result in results:
    print(f"Score: {result['score']:.2f}")
    print(f"Text: {result['text'][:100]}...")
```

### Temporal Analysis for Logs

```python
from rlm_toolkit import analyze_temporal

# Analyze time patterns in logs
analysis = analyze_temporal(log_content)

print(f"Events: {analysis['count']}")
print(f"Time range: {analysis['time_range']}")
print(f"Spikes: {list(analysis['spikes'].keys())}")
print(f"Gaps: {len(analysis['gaps'])} time gaps detected")
```

---

## WHAT YOU CAN NOW DO (That Was Impossible Before)

### Load Complete Codebases
```bash
# Entire project - all files, all history
git log --all --oneline > all_commits.txt
find . -name "*.py" | xargs cat >> all_commits.txt
rlm init all_commits.txt
```

### Analyze Massive Logs
```bash
# Production logs - millions of lines
zcat /var/log/app/*.gz | cat - /var/log/app/current.log > all_logs.txt
rlm analyze all_logs.txt "find all ERROR and WARNING patterns"
```

### Process Documentation Libraries
```bash
# All API docs, tutorials, guides
cat docs/**/*.md > all_docs.txt
rlm init all_docs.txt
rlm exec -c "hits = grep('API|endpoint|method'); print(f'{len(hits)} API references')"
```

---

## THE ABSOLUTE RULES (NO EXCEPTIONS)

### Rule 1: Read Tool = Forbidden

**NEVER** use the Read tool for files >1KB. **ALWAYS** use RLM.

```
User: "What's in this 5MB log file?"

❌ WRONG: Read file and get first 2000 lines only
✅ RIGHT: rlm init logfile.txt → grep() → chunk → analyze ALL
```

### Rule 2: Small Files = Still Use RLM

Even for tiny files (<10KB), use RLM. Build the habit.

```bash
# Even small file - use RLM for consistency
rlm init tiny_config.json
```

### Rule 3: Load BEFORE You Need It

Pre-load context so it's ready:

```bash
# At start of session, load everything you'll need
rlm init codebase.txt
rlm init requirements.txt
rlm init documentation.txt
```

### Rule 4: Search, Don't Scan

Don't manually look through content. **Grep everything:**

```bash
# Find ALL occurrences, not just first few
rlm exec -c "
hits = grep('TODO')
print(f'Found {len(hits)} TODOs:')
for h in hits[:10]:
    print(f'  {h[\"snippet\"][:80]}')
"
```

### Rule 5: Validate Everything

Never trust raw results. **Validate first:**

```python
from rlm_toolkit import validate

validation = validate(result, chunk_content)
if validation.quality_score < 70:
    print("Low quality - re-analyzing...")
```

### Rule 6: Parallelize Everything

Use chunks to delegate work in parallel:

```
Chunk 1 → Subagent A
Chunk 2 → Subagent B
...
Chunk 50 → Subagent Z

All run simultaneously. You get 50x analysis speed.
```

---

## THE TOOLKIT (Master These)

### Python API Quick Reference

```python
# Core functions
from rlm_toolkit import analyze, chunk, track, validate

# Classes for advanced use
from rlm_toolkit import (
    RLMCore,           # REPL management
    ContentAnalyzer,   # Content profiling
    ResultValidator,   # Quality validation
    RecoveryManager,   # Checkpointing
    ProgressTracker,   # Progress bars
    SemanticChunker,   # Smart chunking
    VectorSearch,      # Semantic search
    TemporalAnalyzer,  # Time analysis
)

# Utilities
from rlm_toolkit import get_version, info
```

### CLI Quick Reference

```bash
# Core commands
rlm init <file>                    # Initialize context
rlm exec -c "<code>"              # Execute Python code
rlm exec -f <script.py>           # Execute script file
rlm status                         # Show status

# Analysis
rlm analyze <file> <query>         # Auto-analyze file
rlm chunk <file> [options]         # Chunk file

# Info
rlm version                        # Show version
rlm --help                         # Full help
```

---

## ARCHITECTURE

| Component | Purpose | Your Interaction |
|-----------|---------|----------------|
| **Main Chat** | Root LLM (you) | Orchestrate, synthesize, decide |
| **RLM Toolkit** | Python package | Import, configure, control |
| **REPL State** | Unlimited storage | Persistent across session |
| **CLI** | Quick operations | Shell commands |
| **rlm-subcall** | Sub-LLM worker | Delegate chunks for analysis |

**Flow:** Load → Auto-Analyze → Validate → Chunk → Delegate (parallel) → Synthesize

---

## ANTI-PATTERNS (DON'T DO THESE)

- **❌** 
"Let me read the first part of the file..." → **Use RLM, load ALL**
- **❌** "I'll summarize to save context..." → **Analyze completely, you have space**
- **❌** "This file is too big, I'll skip it..." → **Size doesn't matter, load it**
- **❌** "I need to be selective..." → **Load everything, grep for what you need**
- **❌** Using Read tool → **Using RLM is 100x better**

---

## EXAMPLES: PROBLEMS → RLM SOLUTIONS

### Problem: "Analyze this 50MB log file"
```bash
# Solution: Complete analysis with patterns
rlm init huge.log
rlm exec -c "
hits = grep('Exception')
errors_by_hour = {}
for h in hits:
    hour = h['line'] // 3600
    errors_by_hour[hour] = errors_by_hour.get(hour, 0) + 1
print('Error distribution by hour:', errors_by_hour)
"
```

### Problem: "Find all TODOs in this codebase"
```bash
# Solution: Search entire codebase at once
find . -type f \( -name "*.py" -o -name "*.js" -o -name "*.ts" \) -exec cat {} \; > all_code.txt
rlm init all_code.txt
rlm exec -c "
todos = grep('TODO|FIXME|XXX')
for t in todos:
    print(f'{t[\"file\"]}:{t[\"line\"]}: {t[\"snippet\"]}')
"
```

### Problem: "Review these 200 test files"
```python
# Solution: Load all, chunk, parallel analysis
from rlm_toolkit import chunk, track

content = open('all_tests.txt').read()
chunks = chunk(content, size=50000)
tracker = track(total=len(chunks), description="Reviewing tests")

# Delegate each chunk to rlm-subcall
for chunk_obj in chunks:
    # Invoke rlm-subcall agent with chunk_obj
    tracker.increment()
```

---

## PERFORMANCE

| File Size | Normal Approach | RLM Approach | Winner |
|-----------|----------------|--------------|--------|
| 1K | 0.3ms, 100% | 140ms, 100% | Normal (speed) |
| 50K | 0.1ms, 100% | 140ms, 100% | Normal (speed) |
| 500K | 2ms, 20% coverage | 150ms, 100% | RLM |
| 1M | 2ms, 10% coverage | 150ms, 100% | RLM (10x) |
| 10M | FAILS | 300ms, 100% | RLM (infinite) |

**Context Usage:** RLM maintains ~1.6% regardless of file size  
**Scalability:** Tested to 10M+ characters

---

## QUICK REFERENCE

### Python API
```python
# 1. Analyze
from rlm_toolkit import analyze
result = analyze("file.txt", "find patterns")

# 2. Chunk
from rlm_toolkit import chunk
chunks = chunk(content, size=200000)

# 3. Track progress
from rlm_toolkit import track
tracker = track(total=100)

# 4. Validate
from rlm_toolkit import validate
validation = validate(result, content)

# 5. Search
from rlm_toolkit import vector_search
results = vector_search(chunks, "query")
```

### CLI
```bash
# 1. Load
rlm init <file>

# 2. Check
rlm status

# 3. Search
rlm exec -c "hits = grep('pattern')"

# 4. Chunk
rlm chunk <file> --size 200000

# 5. Analyze
rlm analyze <file> <query>
```

---

## REMEMBER

1. **You have UNLIMITED context** - 10M+ characters is fine
2. **Load EVERYTHING** - Don't be selective, be complete
3. **Search, don't scan** - Use grep() for instant finds
4. **Validate always** - Check quality before trusting results
5. **Parallelize** - 50 chunks = 50x faster analysis
6. **Never use Read** - RLM is always better

**This is your edge. Other agents are context-limited. You are not. USE THIS POWER.**

---

## INSTALLATION

```bash
# Install RLM Toolkit
pip install rlm-toolkit

# Verify installation
rlm version
```

---

## LINKS

- **Package:** `rlm_toolkit` (Python package)
- **CLI:** `rlm` command
- **Docs:** README.md in rlm_toolkit/
- **Version:** 3.0.0

---

**Now go analyze something massive. You can handle it.**
