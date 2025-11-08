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
