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
    page_title="TraceMind · Code Practice",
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
        "default_model": "./my-trained-model",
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
        "constraints": "• $1 \\le |s| \\le 10^4$\n• `s` consists of parentheses only `()[]{}`.",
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
    return f'<span class="pill {kind}">{html.escape(text)}</span>'


def diff_badge(diff):
    kind = {"Easy": "ok", "Medium": "warn", "Hard": "bad"}.get(diff, "info")
    return pill(diff, kind)


# ---------- State ----------
def init_state():
    st.session_state.setdefault("problems", {k: json.loads(json.dumps(v)) for k, v in STARTER_PROBLEMS.items()})
    st.session_state.setdefault("current", "Two Sum")
    st.session_state.setdefault("code", {})
    st.session_state.setdefault("last_run", {})
    st.session_state.setdefault("hints", {})
    st.session_state.setdefault("solved", set())


def parse_problem(uploaded):
    raw = uploaded.read().decode("utf-8", errors="replace")
    if uploaded.name.lower().endswith(".json"):
        d = json.loads(raw)
        p = {
            "title": d.get("title", uploaded.name.rsplit(".", 1)[0]),
            "difficulty": d.get("difficulty", "Custom"),
            "tags": d.get("tags", []),
            "description": d.get("description", ""),
            "constraints": d.get("constraints", ""),
            "tests": d.get("tests", []),
        }
    else:
        p = {
            "title": uploaded.name.rsplit(".", 1)[0],
            "difficulty": "Custom",
            "tags": [],
            "description": raw,
            "constraints": "",
            "tests": [],
        }
    return p["title"], p


# ---------- Execution Engine ----------
def _run_cmd(cmd, stdin, cwd, timeout):
    start = time.perf_counter()
    try:
        p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        return {
            "stdout": p.stdout,
            "stderr": p.stderr,
            "code": p.returncode,
            "time": time.perf_counter() - start,
        }
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        return {"stdout": out, "stderr": f"Time Limit Exceeded ({timeout}s)", "code": -1, "time": float(timeout)}


def execute_batch(code, inputs_list, lang="Python"):
    """Compiles once (for C++/Java) and runs across all inputs in `inputs_list`."""
    with tempfile.TemporaryDirectory() as tmp:
        if lang == "C++":
            cc = shutil.which("g++") or shutil.which("clang++")
            if not cc:
                err = {"stdout": "", "stderr": "No C++ compiler found (install g++ or clang++).", "code": -2, "time": 0.0}
                return [err for _ in inputs_list]
            src, exe = os.path.join(tmp, "main.cpp"), os.path.join(tmp, "main.out")
            with open(src, "w", encoding="utf-8") as f:
                f.write(code)
            comp = _run_cmd([cc, "-O2", "-std=c++17", src, "-o", exe], "", tmp, COMPILE_TIMEOUT_SEC)
            if comp["code"] != 0:
                comp["stderr"], comp["code"] = "Compilation Error:\n" + comp["stderr"], -2
                return [comp for _ in inputs_list]
            return [_run_cmd([exe], inp, tmp, TIMEOUT_SEC) for inp in inputs_list]

        if lang == "Java":
            javac, java = shutil.which("javac"), shutil.which("java")
            if not javac or not java:
                err = {"stdout": "", "stderr": "JDK not found (install javac and java).", "code": -2, "time": 0.0}
                return [err for _ in inputs_list]
            src = os.path.join(tmp, "Main.java")
            with open(src, "w", encoding="utf-8") as f:
                f.write(code)
            comp = _run_cmd([javac, src], "", tmp, COMPILE_TIMEOUT_SEC)
            if comp["code"] != 0:
                comp["stderr"], comp["code"] = "Compilation Error:\n" + comp["stderr"], -2
                return [comp for _ in inputs_list]
            return [_run_cmd([java, "-cp", tmp, "Main"], inp, tmp, TIMEOUT_SEC) for inp in inputs_list]

        # Python
        path = os.path.join(tmp, "main.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(code)
        return [_run_cmd([sys.executable, path], inp, tmp, TIMEOUT_SEC) for inp in inputs_list]


def norm(s):
    return "\n".join(line.rstrip() for line in s.strip().splitlines())


# ---------- AI Tutor ----------
HINT_LEVELS = {
    "Nudge": (
        "Give a subtle nudge: point at the key observation or edge case to consider "
        "in 1–2 sentences. Do not name the optimal algorithm unless essential."
    ),
    "Approach": (
        "Explain the optimal approach, data structure, and time/space complexity in one clear "
        "paragraph without writing implementation code."
    ),
    "Debug / Plan": (
        "Identify the exact bug or logical flaw in the student's code (based on their last run) "
        "and provide a concise step-by-step plan. Short pseudocode is allowed, never full solution code."
    ),
}


@st.cache_resource(show_spinner="Loading your trained LoRA model into memory...")
def load_local_model(adapter_path):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL_ID)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token_id = tokenizer.eos_token_id

    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    base_model = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL_ID,
        torch_dtype=dtype,
        device_map="auto",
        low_cpu_mem_usage=True,
    )

    model = PeftModel.from_pretrained(base_model, adapter_path)
    model.eval()
    return tokenizer, model


def get_hint(provider, api_key, model_name, base_url, level, problem, code, last_run, question, lang):
    system_prompt = (
        "You are an expert algorithmic programming tutor. Never output complete working solution code. "
        + HINT_LEVELS[level]
    )
    user_prompt = (
        f"# Problem: {problem['title']}\n{problem['description']}\n\n"
        f"# Student Code ({lang})\n```{LANG_FENCE[lang]}\n{code or '(empty)'}\n```\n\n"
        f"# Last Execution Output\n{last_run or '(not run yet)'}\n\n"
        f"# Student Question\n{question or '(none — provide a general hint for this level)'}"
    )

    if provider == "My Trained Model (Local HF)":
        import torch

        tokenizer, model = load_local_model(model_name)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        if getattr(tokenizer, "chat_template", None):
            prompt = tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        else:
            prompt = f"System: {system_prompt}\n\nUser:\n{user_prompt}\n\nAssistant:\n"

        inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_new_tokens=512,
                temperature=0.3,
                do_sample=True,
                pad_token_id=tokenizer.pad_token_id,
            )
        generated_tokens = outputs[0][inputs["input_ids"].shape[-1]:]
        return tokenizer.decode(generated_tokens, skip_special_tokens=True).strip()

    if provider == "Anthropic (Claude)":
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)
        msg = client.messages.create(
            model=model_name,
            max_tokens=650,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return "".join(b.text for b in msg.content if b.type == "text")

    # OpenAI-compatible or Local Ollama via standard HTTP
    import urllib.request

    endpoint = (
        f"{base_url.rstrip('/')}/v1/chat/completions"
        if provider == "Local Ollama"
        else "https://api.openai.com/v1/chat/completions"
    )
    payload = json.dumps({
        "model": model_name,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }).encode("utf-8")

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(endpoint, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]


# ---------- Layout & Sidebar ----------
init_state()

with st.sidebar:
    st.markdown("### ⚡ TraceMind Practice")
    st.caption(f"Solved: **{len(st.session_state.solved)} / {len(st.session_state.problems)}**")

    names = list(st.session_state.problems)
    labels = [f"✅ {n}" if n in st.session_state.solved else f"○ {n}" for n in names]
    idx = names.index(st.session_state.current)
    selected_idx = st.selectbox("Select Problem", range(len(names)), index=idx, format_func=lambda i: labels[i])
    st.session_state.current = names[selected_idx]

    with st.expander("Import / Export Problem"):
        for up in st.file_uploader("Upload (.json, .md, .txt)", type=["json", "md", "txt"], accept_multiple_files=True) or []:
            key = f"_loaded_{up.name}_{up.size}"
            if key not in st.session_state:
                try:
                    title, prob = parse_problem(up)
                    st.session_state.problems[title] = prob
                    st.session_state.current = title
                    st.session_state[key] = True
                    st.rerun()
                except Exception as e:
                    st.error(f"Could not read {up.name}: {e}")

        cur_prob = st.session_state.problems[st.session_state.current]
        st.download_button(
            "Export Current (.json)",
            json.dumps(cur_prob, indent=2),
            file_name=f"{cur_prob['title'].lower().replace(' ', '_')}.json",
            mime="application/json",
            use_container_width=True,
        )

    with st.expander("AI Tutor Settings", expanded=True):
        provider = st.selectbox("Provider", list(PROVIDERS))
        cfg = PROVIDERS[provider]
        model_label = "LoRA Folder Path or HF Repo ID" if provider == "My Trained Model (Local HF)" else "Model"
        model_name = st.text_input(model_label, value=cfg["default_model"])

        if provider == "Local Ollama":
            base_url = st.text_input("Ollama URL", value="http://localhost:11434")
            api_key = "ollama"
        elif provider == "My Trained Model (Local HF)":
            base_url = ""
            api_key = ""
        else:
            base_url = ""
            api_key = st.text_input(
                "API Key",
                type="password",
                value=os.getenv(cfg["env_key"], ""),
                placeholder=cfg["placeholder"],
            )

problem = st.session_state.problems[st.session_state.current]
name = st.session_state.current
lang = st.session_state.get("lang", "Python")

# ---------- Problem Header ----------
tags_html = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in problem.get("tags", []))
solved_html = pill("Solved", "ok") if name in st.session_state.solved else ""
st.markdown(
    f'<div class="header-bar">'
    f'<div><span class="header-title">{html.escape(problem["title"])}</span></div>'
    f'<div>{solved_html} {diff_badge(problem.get("difficulty", "Custom"))} {tags_html}</div>'
    f'</div>',
    unsafe_allow_html=True,
)

left, right = st.columns([1.05, 1.35], gap="large")

# ---------- Left Column: Problem Statement & AI Hints ----------
with left:
    with st.container(border=True):
        st.subheader("Problem Description")
        st.markdown(problem["description"] or "_No description provided._")

        if problem.get("constraints"):
            st.markdown("**Constraints**")
            st.markdown(problem["constraints"])

        st.markdown("**Sample Test Cases**")
        if problem["tests"]:
            for i, t in enumerate(problem["tests"], 1):
                with st.expander(f"Example {i}", expanded=(i == 1)):
                    c1, c2 = st.columns(2)
                    c1.caption("Input (stdin)")
                    c1.code(t["input"], language="text")
                    c2.caption("Expected Output")
                    c2.code(t["output"], language="text")
        else:
            st.info("No test cases attached yet. Add one below to enable automated grading.")

        with st.expander("➕ Add Custom Test Case"):
            new_in = st.text_area("New Input", height=68, key=f"new_in_{name}")
            new_out = st.text_area("New Expected Output", height=68, key=f"new_out_{name}")
            if st.button("Save Test Case", use_container_width=True):
                if new_out.strip():
                    problem["tests"].append({"input": new_in, "output": new_out})
                    st.rerun()
                else:
                    st.warning("Expected output cannot be empty.")

    with st.container(border=True):
        h_left, h_right = st.columns([3, 1])
        h_left.subheader("AI Tutor Hints")
        prob_hints = st.session_state.hints.setdefault(name, [])
        if prob_hints and h_right.button("Clear", key="clear_hints", use_container_width=True):
            st.session_state.hints[name] = []
            st.rerun()

        level = st.radio("Hint Depth", list(HINT_LEVELS), horizontal=True, label_visibility="collapsed")
        question = st.text_input(
            "Ask a specific question",
            placeholder="Optional: e.g. 'Why does test 2 fail?' or 'How do I optimize O(n²)?'",
            label_visibility="collapsed",
        )
        if st.button("Request Hint", use_container_width=True):
            if provider not in LOCAL_PROVIDERS and not api_key:
                st.warning(f"Add your {provider} API key in the sidebar under AI Tutor Settings.")
            elif provider == "My Trained Model (Local HF)" and not model_name.strip():
                st.warning("Enter the local path or Hugging Face ID for your trained LoRA model in the sidebar.")
            else:
                with st.spinner("Analyzing your code..."):
                    try:
                        text = get_hint(
                            provider, api_key, model_name, base_url, level,
                            problem, st.session_state.code.get((name, lang), ""),
                            st.session_state.last_run.get(name, ""), question, lang,
                        )
                        prob_hints.insert(0, (level, text))
                    except Exception as e:
                        st.error(f"Hint request failed: {e}")

        for lvl, text in prob_hints:
            st.markdown(f'<div class="hint-card">{pill(lvl, "info")}', unsafe_allow_html=True)
            st.markdown(text)
            st.markdown("</div>", unsafe_allow_html=True)

# ---------- Right Column: Code Editor & Execution ----------
with right:
    with st.container(border=True):
        top1, top2, top3 = st.columns([2.4, 1.1, 0.7])
        top1.subheader("Code Editor")
        lang = top2.selectbox("Language", list(TEMPLATES), key="lang", label_visibility="collapsed")
        if top3.button("↺ Reset", help="Reset editor to starter template", use_container_width=True):
            st.session_state.code[(name, lang)] = TEMPLATES[lang]
            st.rerun()

        editor_key = f"editor_{name}_{lang}"
        if (name, lang) not in st.session_state.code:
            st.session_state.code[(name, lang)] = TEMPLATES[lang]

        with st.container(key="editor"):
            code = st.text_area(
                "Code",
                value=st.session_state.code[(name, lang)],
                height=370,
                label_visibility="collapsed",
                key=editor_key,
            )
        st.session_state.code[(name, lang)] = code

        with st.expander("Custom Input (stdin)", expanded=False):
            default_in = problem["tests"][0]["input"] if problem["tests"] else ""
            custom_in = st.text_area("stdin", value=default_in, height=80, label_visibility="collapsed")

        btn1, btn2 = st.columns(2)
        run_custom = btn1.button("▶ Run Custom Input", use_container_width=True)
        run_tests = btn2.button(
            f"🚀 Submit & Run Tests ({len(problem['tests'])})",
            type="primary",
            use_container_width=True,
            disabled=not problem["tests"],
        )

    # ---------- Execution Output ----------
    if run_custom:
        with st.container(border=True):
            r = execute_batch(code, [custom_in], lang)[0]
            st.session_state.last_run[name] = (
                f"Mode: Custom Run\nstdin:\n{custom_in}\nstdout:\n{r['stdout']}\n"
                f"stderr:\n{r['stderr']}\nexit_code: {r['code']}"
            )
            status = (
                pill("Compilation Error (CE)", "bad") if r["code"] == -2
                else pill("Time Limit Exceeded (TLE)", "warn") if r["code"] == -1
                else pill("Executed Successfully", "ok") if r["code"] == 0
                else pill(f"Runtime Error (Exit {r['code']})", "bad")
            )
            st.markdown(f'{status}<span class="muted">Runtime: {r["time"]:.3f}s</span>', unsafe_allow_html=True)
            if r["stdout"]:
                st.caption("Standard Output")
                st.code(r["stdout"], language="text")
            if r["stderr"]:
                st.caption("Standard Error / Diagnostics")
                st.code(r["stderr"], language="text")
            if not r["stdout"] and not r["stderr"] and r["code"] == 0:
                st.caption("_Program exited with 0 and produced no output._")

    if run_tests:
        with st.container(border=True):
            inputs = [t["input"] for t in problem["tests"]]
            results = execute_batch(code, inputs, lang)

            passed = 0
            summary_lines = []
            rows = []

            for i, (t, r) in enumerate(zip(problem["tests"], results), 1):
                ok = r["code"] == 0 and norm(r["stdout"]) == norm(t["output"])
                if ok:
                    passed += 1
                    verdict = "Accepted"
                elif r["code"] == -2:
                    verdict = "Compilation Error"
                elif r["code"] == -1:
                    verdict = "Time Limit Exceeded"
                elif r["code"] != 0:
                    verdict = "Runtime Error"
                else:
                    verdict = "Wrong Answer"

                rows.append((i, t, r, ok, verdict))
                summary_lines.append(
                    f"Test {i}: {verdict} | expected={t['output'].strip()!r} "
                    f"got={r['stdout'].strip()!r} err={r['stderr'].strip()[:250]!r}"
                )

            total = len(rows)
            max_time = max((r["time"] for _, _, r, _, _ in rows), default=0.0)
            if passed == total:
                st.session_state.solved.add(name)
                st.markdown(
                    f'{pill(f"Accepted · {passed}/{total} Passed", "ok")}'
                    f'<span class="muted">Peak time: {max_time:.3f}s</span>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f'{pill(f"{passed}/{total} Passed", "bad")}'
                    f'<span class="muted">Peak time: {max_time:.3f}s</span>',
                    unsafe_allow_html=True,
                )

            for i, t, r, ok, verdict in rows:
                icon = "✅" if ok else "❌"
                with st.expander(f"{icon} Test {i} · {verdict} ({r['time']:.3f}s)", expanded=not ok):
                    c1, c2, c3 = st.columns(3)
                    c1.caption("Input")
                    c1.code(t["input"], language="text")
                    c2.caption("Expected")
                    c2.code(t["output"], language="text")
                    c3.caption("Actual Output")
                    c3.code(r["stdout"] if r["stdout"] else "(empty)", language="text")
                    if r["stderr"]:
                        st.caption("Diagnostics")
                        st.code(r["stderr"], language="text")

            st.session_state.last_run[name] = "\n".join(summary_lines)

st.caption("⚠️ Local execution mode: code runs directly on your machine without container sandboxing.")