# GitHub Utilities

A collection of Python scripts to automate common GitHub workflows using the GitHub CLI.

## Prerequisites

- Python 3.6 or higher
- [GitHub CLI (gh)](https://cli.github.com/) installed and authenticated

### Installing GitHub CLI

**macOS:**
```bash
brew install gh
```

**Windows:**
```bash
winget install --id GitHub.cli
```

**Linux:**
See [official installation instructions](https://github.com/cli/cli#installation)

### Authenticating GitHub CLI

```bash
gh auth login
```

Follow the prompts to authenticate with your GitHub account.

## Scripts

### 1. Find My PRs (`find_my_prs.py`)

Finds all open pull requests that you own across specified repositories and exports detailed information to a CSV file.

#### Features

- Lists all your open PRs across multiple repositories
- Auto-detects the current Git repository if no repos are specified
- Provides the following information for each PR:
  - Repository name
  - PR number and title
  - PR URL
  - Creation date
  - Last comment date
  - Number of approvals
  - Number of change requests
  - Ready to merge status (based on approvals, draft status, and merge conflicts)
  - Draft status
  - Associated projects
- Outputs data to `my_prs.csv`

#### Configuration

You have two options for specifying which repositories to check:

**Option 1: Auto-detect current repository (recommended)**

Leave the `REPOS` list empty and run the script from within a Git repository:

```python
REPOS = [
    # Leave empty to auto-detect
]
```

Then run from within your repository:
```bash
cd /path/to/your/repo
python /path/to/find_my_prs.py
```

**Option 2: Specify repositories manually**

Edit the `REPOS` list in `find_my_prs.py`:

```python
REPOS = [
    "owner/repo1",
    "owner/repo2",
    "myorg/myrepo",
]
```

#### Usage

**From within a Git repository (auto-detect):**
```bash
python find_my_prs.py
```

**From any location (with configured REPOS list):**
```bash
python find_my_prs.py
```

The script will:
1. Authenticate using your GitHub CLI credentials
2. Check each repository for your open PRs
3. Gather detailed information for each PR
4. Output results to `my_prs.csv`

#### Output Format

The CSV file contains the following columns:

| Column | Description |
|--------|-------------|
| repository | Repository in "owner/repo" format |
| pr_number | Pull request number |
| title | PR title |
| url | Direct URL to the PR |
| created_at | When the PR was created |
| last_comment_date | Date of the most recent comment |
| approvals | Number of approving reviews |
| changes_requested | Number of reviews requesting changes |
| ready_to_merge | "Yes" if PR appears ready to merge |
| is_draft | "Yes" if PR is marked as draft |
| projects | Comma-separated list of associated projects |

#### Example Output

```csv
repository,pr_number,title,url,created_at,last_comment_date,approvals,changes_requested,ready_to_merge,is_draft,projects
myorg/myrepo,123,Add new feature,https://github.com/myorg/myrepo/pull/123,2025-01-15 10:30:00,2025-01-16 14:22:00,2,0,Yes,No,Backend Sprint
myorg/myrepo,124,Fix bug in auth,https://github.com/myorg/myrepo/pull/124,2025-01-14 09:15:00,2025-01-14 11:30:00,0,1,No,No,
```

### 2. PR Review Generator (`pr_review.py`)

Generates a comprehensive markdown review document for a GitHub Pull Request, including all comments, code snippets with context, and file links for AI-assisted review.

#### Features

- Auto-detects PR from current branch or accepts PR number as argument
- Checks branch sync status and warns if local/remote are out of sync
- Fetches both PR-level and file-level review comments
- Generates code snippets with configurable context lines
- Creates relative file links that work in editors like Cursor/VS Code
- Handles outdated comments by showing both original and current code
- Groups multiple comments on the same line together
- Outputs timestamped markdown files to `.pr_reviews/` folder
- Perfect for passing to AI coding assistants like Claude Code

#### Usage

**Auto-detect PR from current branch:**
```bash
cd /path/to/your/repo
git checkout your-pr-branch
python /path/to/pr_review.py
```

**Specify PR number explicitly:**
```bash
cd /path/to/your/repo
python /path/to/pr_review.py 123
```

**Custom context lines:**
```bash
python /path/to/pr_review.py 123 --context 10
```

#### Command-Line Options

- `pr_number` (optional): PR number to review. If omitted, auto-detects from current branch
- `--context N`: Number of context lines to show around code snippets (default: 5)

#### Output Format

The generated markdown includes:

1. **PR Header**: PR number, title, link, author, status, branches, and timestamps
2. **Sync Status Warning**: Shows if local branch is out of sync with remote
3. **PR Description**: The full PR body text
4. **PR Comments**: All conversation-level comments with timestamps and links
5. **Code Review Comments**: File-level comments organized by file, with:
   - File name and line number/range
   - Relative file link (e.g., `validator.py:8`)
   - Code snippet with line numbers
   - For outdated comments: both original code (diff) and current code
   - Comment text with author and timestamp
   - Direct link to comment on GitHub

#### Example Output Structure

```markdown
# PR Review: #6 - Feature: Add input validation module

**PR Link:** https://github.com/user/repo/pull/6
**Author:** @username
**Status:** OPEN
...

---

## ⚠️ Local branch is 2 commit(s) behind remote

**Note:** The review below shows the LOCAL version of the code.

---

## PR Comments

### Comment by @reviewer - 2025-01-15 10:30:00

Great work! Just a few suggestions below.

---

## Code Review Comments

### File: `validator.py`

#### Line 8

[Open in editor](validator.py:8)

```py
   5 |
   6 | def validate_email(email):
   7 |     """Validate an email address."""
   8 |     if not email or "@" not in email:
   9 |         return False
  10 |     return True
```

**@reviewer** - 2025-01-15 10:35:00 [↗](https://github.com/user/repo/pull/6#discussion_r123):

This email validation is too simple. Consider using a regex pattern.

---
```

#### Output Files

Files are saved to `.pr_reviews/` with timestamps:
- `pr_6_review_20251108_113721.md`
- `pr_6_review_20251108_143052.md`

Each run creates a new file, preserving history of reviews.

#### AI Assistant Integration

The generated markdown is optimized for AI coding assistants:
- Clear structure with headers and sections
- Code blocks with language detection
- Relative file links for easy navigation
- Context around code changes
- Attribution for all comments
- Outdated code warnings

Simply pass the generated markdown file to your AI assistant (Claude Code, Cursor, etc.) for comprehensive PR review assistance.

## Troubleshooting

### "gh: command not found"

Make sure GitHub CLI is installed and in your PATH.

### "Error: Could not determine authenticated user"

Run `gh auth login` to authenticate with GitHub.

### Slow performance

If you have many PRs or large repositories, the script may take a while to run as it makes multiple API calls per PR. This is normal.

## Future Enhancements

Ideas for additional scripts to add to this collection:
- PR review reminder script
- Stale PR identifier
- Team PR dashboard generator
- Release notes generator from PRs

## License

MIT
