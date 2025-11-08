#!/usr/bin/env python3
"""
Generate a markdown review document for a GitHub Pull Request.
Includes comments, code snippets, and links to files for AI-assisted review.
"""

import subprocess
import json
import sys
import os
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import argparse


# Default configuration
DEFAULT_CONTEXT_LINES = 5


def run_command(args: List[str], check: bool = True) -> Tuple[str, str, int]:
    """Run a command and return stdout, stderr, and return code."""
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            check=check
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.CalledProcessError as e:
        return e.stdout.strip(), e.stderr.strip(), e.returncode


def get_current_repo() -> Optional[str]:
    """Get the current Git repository in 'owner/repo' format."""
    stdout, _, returncode = run_command(
        ["gh", "repo", "view", "--json", "nameWithOwner"],
        check=False
    )

    if returncode == 0:
        try:
            repo_data = json.loads(stdout)
            return repo_data.get("nameWithOwner")
        except json.JSONDecodeError:
            pass

    return None


def get_current_branch() -> Optional[str]:
    """Get the current Git branch name."""
    stdout, _, returncode = run_command(["git", "branch", "--show-current"], check=False)
    return stdout if returncode == 0 else None


def get_pr_for_branch(repo: str, branch: str) -> Optional[int]:
    """Get the PR number for a given branch."""
    stdout, _, returncode = run_command([
        "gh", "pr", "list",
        "--repo", repo,
        "--head", branch,
        "--json", "number",
        "--limit", "1"
    ], check=False)

    if returncode == 0 and stdout:
        try:
            prs = json.loads(stdout)
            if prs:
                return prs[0].get("number")
        except json.JSONDecodeError:
            pass

    return None


def get_pr_info(repo: str, pr_number: int) -> Optional[Dict]:
    """Get detailed PR information."""
    stdout, _, returncode = run_command([
        "gh", "pr", "view", str(pr_number),
        "--repo", repo,
        "--json", "number,title,url,baseRefName,headRefName,state,author,createdAt,updatedAt,body"
    ], check=False)

    if returncode == 0:
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            pass

    return None


def check_branch_sync(repo: str, pr_info: Dict) -> Dict[str, any]:
    """Check if local branch is in sync with remote PR branch."""
    current_branch = get_current_branch()
    pr_branch = pr_info.get("headRefName")

    sync_info = {
        "current_branch": current_branch,
        "pr_branch": pr_branch,
        "is_on_pr_branch": current_branch == pr_branch,
        "is_synced": False,
        "ahead": 0,
        "behind": 0,
        "message": ""
    }

    if not sync_info["is_on_pr_branch"]:
        sync_info["message"] = f"⚠️ You are on branch '{current_branch}' but PR is for '{pr_branch}'"
        return sync_info

    # Check if branch is up to date with remote
    stdout, _, returncode = run_command([
        "git", "rev-list", "--left-right", "--count",
        f"origin/{pr_branch}...HEAD"
    ], check=False)

    if returncode == 0:
        try:
            behind, ahead = map(int, stdout.split())
            sync_info["ahead"] = ahead
            sync_info["behind"] = behind
            sync_info["is_synced"] = (ahead == 0 and behind == 0)

            if not sync_info["is_synced"]:
                parts = []
                if behind > 0:
                    parts.append(f"{behind} commit(s) behind remote")
                if ahead > 0:
                    parts.append(f"{ahead} commit(s) ahead of remote")
                sync_info["message"] = f"⚠️ Local branch is {' and '.join(parts)}"
        except (ValueError, AttributeError):
            pass

    return sync_info


def get_pr_comments(repo: str, pr_number: int) -> List[Dict]:
    """Get PR-level comments (conversation tab)."""
    stdout, _, returncode = run_command([
        "gh", "api",
        f"repos/{repo}/issues/{pr_number}/comments",
        "--paginate"
    ], check=False)

    if returncode == 0 and stdout:
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            pass

    return []


def get_review_comments(repo: str, pr_number: int) -> List[Dict]:
    """Get file-level review comments."""
    stdout, _, returncode = run_command([
        "gh", "api",
        f"repos/{repo}/pulls/{pr_number}/comments",
        "--paginate"
    ], check=False)

    if returncode == 0 and stdout:
        try:
            return json.loads(stdout)
        except json.JSONDecodeError:
            pass

    return []


def get_file_content_at_line(file_path: str, start_line: int, end_line: int, context: int = 5) -> Optional[str]:
    """Get file content around specified lines with context."""
    if not os.path.exists(file_path):
        return None

    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        # Calculate range with context
        context_start = max(1, start_line - context)
        context_end = min(len(lines), end_line + context)

        # Extract lines (convert to 0-indexed)
        snippet_lines = lines[context_start - 1:context_end]

        # Add line numbers
        numbered_lines = []
        for i, line in enumerate(snippet_lines, start=context_start):
            numbered_lines.append(f"{i:4d} | {line.rstrip()}")

        return "\n".join(numbered_lines)
    except Exception as e:
        return f"Error reading file: {e}"


def format_date(date_str: str) -> str:
    """Format ISO date string to readable format."""
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, AttributeError):
        return date_str


def generate_markdown(
    repo: str,
    pr_info: Dict,
    sync_info: Dict,
    pr_comments: List[Dict],
    review_comments: List[Dict],
    context_lines: int
) -> str:
    """Generate the markdown review document."""

    md_lines = []

    # Header
    md_lines.append(f"# PR Review: #{pr_info['number']} - {pr_info['title']}")
    md_lines.append("")
    md_lines.append(f"**PR Link:** {pr_info['url']}")
    md_lines.append(f"**Author:** @{pr_info['author']['login']}")
    md_lines.append(f"**Status:** {pr_info['state']}")
    md_lines.append(f"**Base Branch:** `{pr_info['baseRefName']}`")
    md_lines.append(f"**Head Branch:** `{pr_info['headRefName']}`")
    md_lines.append(f"**Created:** {format_date(pr_info['createdAt'])}")
    md_lines.append(f"**Updated:** {format_date(pr_info['updatedAt'])}")
    md_lines.append("")

    # Sync status warning
    if not sync_info["is_synced"] or not sync_info["is_on_pr_branch"]:
        md_lines.append("---")
        md_lines.append("")
        md_lines.append(f"## {sync_info['message']}")
        md_lines.append("")
        md_lines.append("**Note:** The review below shows the LOCAL version of the code.")
        md_lines.append("")
        md_lines.append("---")
        md_lines.append("")

    # PR Description
    if pr_info.get("body"):
        md_lines.append("## PR Description")
        md_lines.append("")
        md_lines.append(pr_info["body"])
        md_lines.append("")
        md_lines.append("---")
        md_lines.append("")

    # PR-level comments
    if pr_comments:
        md_lines.append("## PR Comments")
        md_lines.append("")

        for comment in pr_comments:
            author = comment.get("user", {}).get("login", "unknown")
            created = format_date(comment.get("created_at", ""))
            body = comment.get("body", "")
            comment_url = comment.get("html_url", "")

            md_lines.append(f"### Comment by @{author} - {created}")
            md_lines.append("")
            md_lines.append(f"[View on GitHub]({comment_url})")
            md_lines.append("")
            md_lines.append(body)
            md_lines.append("")
            md_lines.append("---")
            md_lines.append("")

    # File-level review comments
    if review_comments:
        md_lines.append("## Code Review Comments")
        md_lines.append("")

        # Group comments by file and line
        comments_by_file = {}
        for comment in review_comments:
            file_path = comment.get("path", "unknown")
            if file_path not in comments_by_file:
                comments_by_file[file_path] = []
            comments_by_file[file_path].append(comment)

        # Sort files
        for file_path in sorted(comments_by_file.keys()):
            md_lines.append(f"### File: `{file_path}`")
            md_lines.append("")

            # Group comments by line range
            file_comments = comments_by_file[file_path]

            # Sort by line number
            file_comments.sort(key=lambda c: (
                c.get("original_line") or c.get("line") or 0,
                c.get("start_line") or c.get("line") or 0
            ))

            # Process each comment
            processed_ranges = set()

            for comment in file_comments:
                # Determine if comment is outdated
                is_outdated = comment.get("original_position") is not None

                # Get line information
                if is_outdated:
                    line = comment.get("original_line")
                    start_line = comment.get("original_start_line") or line
                else:
                    line = comment.get("line")
                    start_line = comment.get("start_line") or line

                if not line:
                    continue

                end_line = line
                line_range = (start_line, end_line)

                # Check if we've already processed this range
                if line_range in processed_ranges:
                    # Just add the comment
                    author = comment.get("user", {}).get("login", "unknown")
                    created = format_date(comment.get("created_at", ""))
                    body = comment.get("body", "")
                    comment_url = comment.get("html_url", "")

                    md_lines.append(f"**@{author}** - {created} [↗]({comment_url}):")
                    md_lines.append("")
                    md_lines.append(body)
                    md_lines.append("")
                    continue

                processed_ranges.add(line_range)

                # Create section header with file link
                if start_line == end_line:
                    line_ref = f"L{line}"
                    md_lines.append(f"#### Line {line}")
                else:
                    line_ref = f"L{start_line}-L{end_line}"
                    md_lines.append(f"#### Lines {start_line}-{end_line}")

                md_lines.append("")
                md_lines.append(f"[Open in editor]({file_path}:{line})")
                md_lines.append("")

                # Handle outdated comments
                if is_outdated:
                    md_lines.append("**⚠️ OUTDATED CODE** - Code has changed since this comment was made")
                    md_lines.append("")

                    # Show original code if available
                    if comment.get("diff_hunk"):
                        md_lines.append("**Original Code (when comment was made):**")
                        md_lines.append("")
                        md_lines.append("```diff")
                        md_lines.append(comment["diff_hunk"])
                        md_lines.append("```")
                        md_lines.append("")

                    # Show current code
                    md_lines.append("**Current Code (local version):**")
                    md_lines.append("")
                    current_code = get_file_content_at_line(file_path, start_line, end_line, context_lines)
                    if current_code:
                        # Detect language from file extension
                        ext = os.path.splitext(file_path)[1].lstrip('.')
                        md_lines.append(f"```{ext}")
                        md_lines.append(current_code)
                        md_lines.append("```")
                    else:
                        md_lines.append("```")
                        md_lines.append("(File not found or unable to read)")
                        md_lines.append("```")
                    md_lines.append("")
                else:
                    # Show current code
                    current_code = get_file_content_at_line(file_path, start_line, end_line, context_lines)
                    if current_code:
                        # Detect language from file extension
                        ext = os.path.splitext(file_path)[1].lstrip('.')
                        md_lines.append(f"```{ext}")
                        md_lines.append(current_code)
                        md_lines.append("```")
                    else:
                        md_lines.append("```")
                        md_lines.append("(File not found or unable to read)")
                        md_lines.append("```")
                    md_lines.append("")

                # Add comment(s) for this line range
                # Collect all comments for this exact range
                range_comments = [c for c in file_comments
                                 if (c.get("original_line") or c.get("line")) == line
                                 and (c.get("original_start_line") or c.get("start_line") or c.get("line")) == start_line]

                for range_comment in range_comments:
                    author = range_comment.get("user", {}).get("login", "unknown")
                    created = format_date(range_comment.get("created_at", ""))
                    body = range_comment.get("body", "")
                    comment_url = range_comment.get("html_url", "")

                    # Check if resolved (GitHub API doesn't expose this directly for review comments)
                    # We'll mark it based on the comment state if available
                    # For now, we can't reliably detect resolved status via API

                    md_lines.append(f"**@{author}** - {created} [↗]({comment_url}):")
                    md_lines.append("")
                    md_lines.append(body)
                    md_lines.append("")

                md_lines.append("---")
                md_lines.append("")

    # Footer
    md_lines.append("")
    md_lines.append(f"*Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*")

    return "\n".join(md_lines)


def main():
    """Main function."""
    parser = argparse.ArgumentParser(
        description="Generate a markdown review document for a GitHub Pull Request"
    )
    parser.add_argument(
        "pr_number",
        type=int,
        nargs="?",
        help="PR number (optional if running from PR branch)"
    )
    parser.add_argument(
        "--context",
        type=int,
        default=DEFAULT_CONTEXT_LINES,
        help=f"Number of context lines around code snippets (default: {DEFAULT_CONTEXT_LINES})"
    )

    args = parser.parse_args()

    # Get current repository
    print("Detecting repository...", file=sys.stderr)
    repo = get_current_repo()
    if not repo:
        print("Error: Could not detect GitHub repository. Are you in a Git repository?", file=sys.stderr)
        sys.exit(1)

    print(f"Repository: {repo}", file=sys.stderr)

    # Determine PR number
    pr_number = args.pr_number

    if not pr_number:
        print("No PR number provided, detecting from current branch...", file=sys.stderr)
        current_branch = get_current_branch()
        if not current_branch:
            print("Error: Could not determine current branch", file=sys.stderr)
            sys.exit(1)

        pr_number = get_pr_for_branch(repo, current_branch)
        if not pr_number:
            print(f"Error: No PR found for branch '{current_branch}'", file=sys.stderr)
            sys.exit(1)

        print(f"Found PR #{pr_number} for branch '{current_branch}'", file=sys.stderr)
    else:
        print(f"Using PR #{pr_number}", file=sys.stderr)

    # Get PR info
    print("Fetching PR information...", file=sys.stderr)
    pr_info = get_pr_info(repo, pr_number)
    if not pr_info:
        print(f"Error: Could not fetch information for PR #{pr_number}", file=sys.stderr)
        sys.exit(1)

    # Check branch sync
    print("Checking branch synchronization...", file=sys.stderr)
    sync_info = check_branch_sync(repo, pr_info)

    # Get comments
    print("Fetching PR comments...", file=sys.stderr)
    pr_comments = get_pr_comments(repo, pr_number)
    print(f"Found {len(pr_comments)} PR-level comment(s)", file=sys.stderr)

    print("Fetching review comments...", file=sys.stderr)
    review_comments = get_review_comments(repo, pr_number)
    print(f"Found {len(review_comments)} file-level comment(s)", file=sys.stderr)

    # Generate markdown
    print("Generating markdown...", file=sys.stderr)
    markdown = generate_markdown(
        repo,
        pr_info,
        sync_info,
        pr_comments,
        review_comments,
        args.context
    )

    # Create output directory
    output_dir = ".pr_reviews"
    os.makedirs(output_dir, exist_ok=True)

    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(output_dir, f"pr_{pr_number}_review_{timestamp}.md")

    # Write to file
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(markdown)

    print(f"\n✓ Review document generated: {output_file}", file=sys.stderr)
    print(f"✓ PR #{pr_number}: {pr_info['title']}", file=sys.stderr)


if __name__ == "__main__":
    main()
