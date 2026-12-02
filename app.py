import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import streamlit as st

st.set_page_config(
    page_title="Codelearn · Code Practice",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Configuration ----------
TIMEOUT_SEC = 5
COMPILE_TIMEOUT_SEC = 30
BASE_MODEL_ID = "Qwen/Qwen2.5-Coder-1.5B-Instruct"

PROVIDERS = {
    "My Trained Model (Local HF)": {
        "default_model": "./sujonaiml/codelearn",
        "env_key": "",
        "placeholder": "./my-trained-model or username/repo-name",
    },
    "Local Ollama": {
        "default_model": "qwen2.5-coder:7b",
        "env_key": "",
        "placeholder": "http://localhost:11434",
    },
    "Anthropic (Claude)": {
        "default_model": "claude-sonnet-4-6",
        "env_key": "ANTHROPIC_API_KEY",
        "placeholder": "sk-ant-...",
    },
    "OpenAI-Compatible API": {
        "default_model": "gpt-4o-mini",
        "env_key": "OPENAI_API_KEY",
        "placeholder": "sk-...",
    },
}

LOCAL_PROVIDERS = {"My Trained Model (Local HF)", "Local Ollama"}

TEMPLATES = {
    "Python": (
        "import sys\n\n"
        "def solve():\n"
        "    # write your solution here\n"
        "    pass\n\n"
        "if __name__ == '__main__':\n"
        "    solve()\n"
    ),
    "C++": (
        "#include <bits/stdc++.h>\n"
        "using namespace std;\n\n"
        "int main() {\n"
        "    ios::sync_with_stdio(false);\n"
        "    cin.tie(nullptr);\n\n"
        "    // write your solution here\n\n"
        "    return 0;\n"
        "}\n"
    ),
    "Java": (
        "import java.io.*;\n"
        "import java.util.*;\n\n"
        "public class Main {\n"
        "    public static void main(String[] args) throws Exception {\n"
        "        Scanner sc = new Scanner(System.in);\n"
        "        // write your solution here\n"
        "    }\n"
        "}\n"
    ),
}
LANG_FENCE = {"Python": "python", "C++": "cpp", "Java": "java"}

STARTER_PROBLEMS = {
    "Two Sum": {
        "title": "Two Sum",
        "difficulty": "Easy",
        "tags": ["Array", "Hash Table"],
        "description": (
            "Read `n` and a target `t` from the first line, then `n` space-separated integers "
            "from the second line.\n\n"
            "Print the **0-based indices** of the two numbers that add up to `t`, separated by a space "
            "(smaller index first). Assume exactly one valid pair exists."
        ),
        "constraints": "• $2 \\le n \\le 10^5$\n• $-10^9 \\le a_i, t \\le 10^9$",
        "tests": [
            {"input": "4 9\n2 7 11 15\n", "output": "0 1"},
            {"input": "3 6\n3 2 4\n", "output": "1 2"},
            {"input": "2 6\n3 3\n", "output": "0 1"},
        ],
    },
    "Valid Parentheses": {
        "title": "Valid Parentheses",
        "difficulty": "Easy",
        "tags": ["String", "Stack"],
        "description": (
            "Given a string `s` containing just the characters `(`, `)`, `{`, `}`, `[` and `]`, "
            "determine if the input string is valid.\n\n"
            "Print `YES` if valid, otherwise print `NO`."
        ),
        "constraints": "• $1 \\le \vert{}s\vert{} \\le 10^4$\n• `s` consists of parentheses only `()[]{}`.",
        "tests": [
            {"input": "()[]{}\n", "output": "YES"},
            {"input": "(]\n", "output": "NO"},
            {"input": "([{}])\n", "output": "YES"},
        ],
    },
    "Binary Search": {
        "title": "Binary Search",
        "difficulty": "Easy",
        "tags": ["Array", "Binary Search"],
        "description": (
            "Read `n` and `target` on the first line, followed by `n` sorted distinct integers on the second line.\n\n"
            "Print the **0-based index** of `target` if it exists, or `-1` otherwise."
        ),
        "constraints": "• $1 \\le n \\le 10^5$\n• Array is strictly increasing.",
        "tests": [
            {"input": "6 9\n-1 0 3 5 9 12\n", "output": "4"},
            {"input": "6 2\n-1 0 3 5 9 12\n", "output": "-1"},
        ],
    },
}

# ---------- Styling ----------
st.markdown("""
<style>
:root {
  --bg-card: #ffffff;
  --line: #e2e8f0;
  --text: #0f172a;
  --muted: #64748b;
  --accent: #2563eb;
}
#MainMenu, footer, [data-testid="stToolbar"] { visibility: hidden; }
.block-container { max-width: 1440px; padding: 1.25rem 2rem 2.5rem; }

.header-bar {
  display: flex; align-items: center; justify-content: space-between;
  padding-bottom: 0.85rem; border-bottom: 1px solid var(--line); margin-bottom: 1.15rem;
}
.header-title { font-size: 1.55rem; font-weight: 700; color: var(--text); margin: 0; }
.tag {
  display: inline-block; padding: 2px 9px; border-radius: 6px;
  font-size: 0.75rem; font-weight: 500; background: #f1f5f9; color: #475569; margin-right: 5px;
}

div[data-testid="stVerticalBlockBorderWrapper"] {
  border-radius: 10px !important;
  border: 1px solid var(--line) !important;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}

.st-key-editor textarea {
  font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace !important;
  font-size: 13.5px !important;
  line-height: 1.6 !important;
  background: #0f172a !important;
  color: #f8fafc !important;
  border-radius: 8px !important;
  border: 1px solid #1e293b !important;
  tab-size: 4;
}

.stButton > button { border-radius: 7px; font-weight: 500; transition: all 0.15s ease; }
.stButton > button[kind="primary"] {
  background: var(--accent); border-color: var(--accent); color: #fff;
}
.stButton > button[kind="primary"]:hover { background: #1d4ed8; border-color: #1d4ed8; }

.pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2px 10px; border-radius: 999px; font-size: 0.78rem; font-weight: 600;
}
.ok   { color: #15803d; background: #dcfce7; border: 1px solid #bbf7d0; }
.bad  { color: #b91c1c; background: #fee2e2; border: 1px solid #fecaca; }
.warn { color: #b45309; background: #fef3c7; border: 1px solid #fde68a; }
.info { color: #334155; background: #f1f5f9; border: 1px solid #e2e8f0; }
.muted { color: var(--muted); font-size: 0.82rem; margin-left: 0.5rem; }

.hint-card {
  background: #f8fafc; border-left: 3px solid var(--accent);
  padding: 0.75rem 0.9rem; border-radius: 0 8px 8px 0; margin-top: 0.6rem;
}
</style>
""", unsafe_allow_html=True)


def pill(text, kind="info"):