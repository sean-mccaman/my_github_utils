#!/usr/bin/env python3
"""
Find all open PRs owned by the authenticated user across specified repositories.
Outputs a CSV with PR details including approval status, comments, and project information.
"""

import subprocess
import json
import csv
import sys
from datetime import datetime
from typing import List, Dict, Optional


# Configuration: List the repositories you want to check
# Leave this list empty to auto-detect the current Git repository
REPOS = [
    # "owner/repo1",
    # "owner/repo2",
    # Add more repositories in "owner/repo" format
]


def run_gh_command(args: List[str]) -> str:
    """Run a GitHub CLI command and return the output."""
    try:
        result = subprocess.run(
            ["gh"] + args,
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"Error running gh command: {e.stderr}", file=sys.stderr)
        return ""


def get_authenticated_user() -> str:
    """Get the currently authenticated GitHub user."""
    user_json = run_gh_command(["api", "user"])
    if user_json:
        user_data = json.loads(user_json)
        return user_data.get("login", "")
    return ""


def get_current_repo() -> Optional[str]:
    """Get the current Git repository in 'owner/repo' format."""
    try:
        # Try to get the repo using gh repo view
        result = subprocess.run(
            ["gh", "repo", "view", "--json", "nameWithOwner"],
            capture_output=True,
            text=True,
            check=True
        )
        repo_data = json.loads(result.stdout)
        return repo_data.get("nameWithOwner")
    except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError):
        # Fall back to git remote
        try:
            result = subprocess.run(
                ["git", "remote", "get-url", "origin"],
                capture_output=True,
                text=True,
                check=True
            )
            remote_url = result.stdout.strip()

            # Parse GitHub URL (supports both HTTPS and SSH)
            # SSH: git@github.com:owner/repo.git
            # HTTPS: https://github.com/owner/repo.git
            if "github.com" in remote_url:
                if remote_url.startswith("git@github.com:"):
                    repo_path = remote_url.replace("git@github.com:", "")
                elif "github.com/" in remote_url:
                    repo_path = remote_url.split("github.com/")[1]
                else:
                    return None

                # Remove .git suffix if present
                repo_path = repo_path.replace(".git", "")
                return repo_path
        except subprocess.CalledProcessError:
            pass

    return None


def get_pr_reviews(repo: str, pr_number: int) -> Dict[str, int]:
    """Get review counts for a PR."""
    reviews_json = run_gh_command([
        "api",
        f"repos/{repo}/pulls/{pr_number}/reviews",
        "--paginate"
    ])

    if not reviews_json:
        return {"approvals": 0, "changes_requested": 0}

    reviews = json.loads(reviews_json)

    # Count latest review state per reviewer
    reviewer_states = {}
    for review in reviews:
        reviewer = review.get("user", {}).get("login")
        state = review.get("state")
        if reviewer and state:
            reviewer_states[reviewer] = state

    approvals = sum(1 for state in reviewer_states.values() if state == "APPROVED")
    changes_requested = sum(1 for state in reviewer_states.values() if state == "CHANGES_REQUESTED")

    return {"approvals": approvals, "changes_requested": changes_requested}


def get_last_comment_date(repo: str, pr_number: int) -> Optional[str]:
    """Get the date of the last comment on a PR."""
    comments_json = run_gh_command([
        "api",
        f"repos/{repo}/issues/{pr_number}/comments",
        "--paginate"
    ])

    if not comments_json:
        return None

    comments = json.loads(comments_json)
    if not comments:
        return None

    # Get the most recent comment
    last_comment = max(comments, key=lambda c: c.get("created_at", ""))
    return last_comment.get("created_at", None)


def get_pr_projects(repo: str, pr_number: int) -> str:
    """Get project names associated with a PR."""
    # Get project cards for the PR
    pr_json = run_gh_command([
        "api",
        f"repos/{repo}/issues/{pr_number}",
        "--jq",
        ".project_cards"
    ])

    # Note: GitHub's new Projects (v2) API is different
    # This attempts to get classic projects; may need adjustment for Projects v2
    timeline_json = run_gh_command([
        "api",
        f"repos/{repo}/issues/{pr_number}/timeline",
        "--paginate"
    ])

    if not timeline_json:
        return ""

    try:
        timeline = json.loads(timeline_json)
        projects = []
        for event in timeline:
            if event.get("event") == "added_to_project":
                project_name = event.get("project_card", {}).get("project_name", "")
                if project_name and project_name not in projects:
                    projects.append(project_name)
        return ", ".join(projects) if projects else ""
    except json.JSONDecodeError:
        return ""


def is_ready_to_merge(pr_data: Dict, review_counts: Dict[str, int]) -> bool:
    """Determine if a PR is ready to merge based on various criteria."""
    # Check if draft
    if pr_data.get("isDraft"):
        return False

    # Check if there are requested changes
    if review_counts.get("changes_requested", 0) > 0:
        return False

    # Check if there's at least one approval (customize this logic as needed)
    if review_counts.get("approvals", 0) < 1:
        return False

    # Check merge state
    mergeable_state = pr_data.get("mergeStateStatus", "")
    if mergeable_state in ["BLOCKED", "DIRTY"]:
        return False

    return True


def get_prs_for_repo(repo: str, username: str) -> List[Dict]:
    """Get all open PRs for a repository authored by the user."""
    prs_json = run_gh_command([
        "pr", "list",
        "--repo", repo,
        "--author", username,
        "--state", "open",
        "--json", "number,title,createdAt,url,isDraft,mergeStateStatus",
        "--limit", "1000"
    ])

    if not prs_json:
        return []

    try:
        return json.loads(prs_json)
    except json.JSONDecodeError:
        return []


def format_date(date_str: Optional[str]) -> str:
    """Format ISO date string to readable format."""
    if not date_str:
        return ""

    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, AttributeError):
        return date_str or ""


def main():
    """Main function to gather PR information and output to CSV."""
    print("Getting authenticated user...", file=sys.stderr)
    username = get_authenticated_user()

    if not username:
        print("Error: Could not determine authenticated user", file=sys.stderr)
        sys.exit(1)

    print(f"Authenticated as: {username}", file=sys.stderr)

    # Determine which repositories to check
    repos_to_check = REPOS
    if not repos_to_check:
        print("No repositories specified, detecting current Git repository...", file=sys.stderr)
        current_repo = get_current_repo()
        if current_repo:
            repos_to_check = [current_repo]
            print(f"Found current repository: {current_repo}", file=sys.stderr)
        else:
            print("Error: Could not detect current Git repository.", file=sys.stderr)
            print("Please either:", file=sys.stderr)
            print("  1. Run this script from within a Git repository, or", file=sys.stderr)
            print("  2. Specify repositories in the REPOS list", file=sys.stderr)
            sys.exit(1)

    all_pr_data = []

    for repo in repos_to_check:
        print(f"Checking repository: {repo}...", file=sys.stderr)
        prs = get_prs_for_repo(repo, username)

        for pr in prs:
            pr_number = pr["number"]
            print(f"  Processing PR #{pr_number}...", file=sys.stderr)

            # Get review counts
            review_counts = get_pr_reviews(repo, pr_number)

            # Get last comment date
            last_comment = get_last_comment_date(repo, pr_number)

            # Get projects
            projects = get_pr_projects(repo, pr_number)

            # Determine if ready to merge
            ready = is_ready_to_merge(pr, review_counts)

            pr_info = {
                "repository": repo,
                "pr_number": pr_number,
                "title": pr["title"],
                "url": pr["url"],
                "created_at": format_date(pr["createdAt"]),
                "last_comment_date": format_date(last_comment),
                "approvals": review_counts["approvals"],
                "changes_requested": review_counts["changes_requested"],
                "ready_to_merge": "Yes" if ready else "No",
                "projects": projects,
                "is_draft": "Yes" if pr.get("isDraft") else "No"
            }

            all_pr_data.append(pr_info)

    # Write to CSV
    output_file = "my_prs.csv"

    if not all_pr_data:
        print("No open PRs found.", file=sys.stderr)
        return

    fieldnames = [
        "repository",
        "pr_number",
        "title",
        "url",
        "created_at",
        "last_comment_date",
        "approvals",
        "changes_requested",
        "ready_to_merge",
        "is_draft",
        "projects"
    ]

    with open(output_file, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_pr_data)

    print(f"\nSuccess! Found {len(all_pr_data)} PR(s).", file=sys.stderr)
    print(f"Output written to: {output_file}", file=sys.stderr)


if __name__ == "__main__":
    main()
