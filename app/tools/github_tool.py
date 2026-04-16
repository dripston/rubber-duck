import os
from github import Github, GithubException
from dotenv import load_dotenv

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

def get_github_client():
    if not GITHUB_TOKEN:
        return Github()
    return Github(GITHUB_TOKEN)

def parse_repo_url(repo_url: str) -> str:
    """Parses owner/repo from a GitHub URL."""
    parts = repo_url.rstrip("/").split("/")
    if len(parts) >= 2:
        return f"{parts[-2]}/{parts[-1]}"
    raise ValueError("Invalid GitHub repository URL")

async def get_file_structure(repo_url: str):
    """Returns a flat list of files and directories in the repo."""
    try:
        g = get_github_client()
        repo_name = parse_repo_url(repo_url)
        repo = g.get_repo(repo_name)
        
        # Get the default branch (usually main or master)
        default_branch = repo.default_branch
        tree = repo.get_git_tree(default_branch, recursive=True)
        
        file_tree = []
        for element in tree.tree:
            file_tree.append({
                "path": element.path,
                "type": "dir" if element.type == "tree" else "file"
            })
        
        return file_tree
    except GithubException as e:
        return {"error": f"GitHub API error: {e.data.get('message', str(e))}"}
    except Exception as e:
        return {"error": str(e)}

async def read_files(repo_url: str, file_paths: list[str]):
    """Reads raw content of specified files."""
    try:
        g = get_github_client()
        repo_name = parse_repo_url(repo_url)
        repo = g.get_repo(repo_name)
        
        results = {}
        for path in file_paths:
            try:
                content = repo.get_contents(path)
                results[path] = content.decoded_content.decode("utf-8")
            except Exception as e:
                results[path] = f"Error reading file: {str(e)}"
        
        return results
    except Exception as e:
        return {"error": str(e)}

async def get_github_history(repo_url: str, limit: int = 10):
    """Returns the last N commits with details."""
    try:
        g = get_github_client()
        repo_name = parse_repo_url(repo_url)
        repo = g.get_repo(repo_name)
        
        commits = repo.get_commits()[:limit]
        history = []
        
        for commit in commits:
            history.append({
                "sha": commit.sha,
                "message": commit.commit.message,
                "author": commit.commit.author.name,
                "date": commit.commit.author.date.isoformat(),
                "files_changed": [f.filename for f in commit.files]
            })
        
        return history
    except Exception as e:
        return {"error": str(e)}
