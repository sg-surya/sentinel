"""Read bounded project source excerpts, masking recognized credential patterns.

A receipt records only a relative file and line range; it proves a tool read,
not that the agent's conclusion is correct. Detection is not exhaustive.
"""
import re
from pathlib import Path
from security import COMPILED

CREDENTIAL_LINE=re.compile(r'''(?i)(?:["']?(?:api[_-]?key|client[_-]?secret|password|access[_-]?token|refresh[_-]?token|private[_-]?key|secret[_-]?key|authorization)["']?\s*[:=]\s*["'][^"'\n]+|\b(?:AIza[\w-]{12,}|gh[pousr]_[A-Za-z0-9_]{12,}|sk-[A-Za-z0-9_-]{12,}|AKIA[A-Z0-9]{16})\b|\bBearer\s+[A-Za-z0-9._~+/-]{8,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)''')
PRIVATE_BLOCK=re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)',re.I)
SENSITIVE_NAME=re.compile(r'(?i)(^\.env($|\.)|\.pem$|\.key$|\.p12$|\.pfx$|\.jks$|service.?account|credential|secret|token|id_rsa|id_ed25519|^\.npmrc$|^\.netrc$|^\.pypirc$)')
BLOCKED_DIRS={'.git','.sentinel','.agents','.claude','.cursor','.opencode','.windsurf','.gemini','node_modules','.next','dist','build','.venv','venv'}
ALLOWED_SUFFIXES={'.js','.jsx','.ts','.tsx','.mjs','.cjs','.vue','.svelte','.py','.sql','.prisma','.rules','.css','.scss','.html','.json','.yaml','.yml','.toml','.md'}

def redact_lines(text):
    text=PRIVATE_BLOCK.sub(lambda m:'\n'.join('[REDACTED: private key material]' for _ in m.group().split('\n')),text)
    return ['[REDACTED: possible credential literal]' if CREDENTIAL_LINE.search(line) or COMPILED['secret_literal'].search(line) else line for line in text.splitlines()]

def excerpt(root,relative,start,end):
    if not isinstance(start,int) or not isinstance(end,int) or start<1 or end<start or end-start>=120:
        raise ValueError('Choose a bounded line range of at most 120 lines')
    rel=Path(relative)
    if rel.anchor or ':' in relative or '..' in rel.parts or any(p.lower() in BLOCKED_DIRS or SENSITIVE_NAME.search(p) for p in rel.parts):
        raise ValueError('Source path excluded from agent inspection')
    p=root
    for part in rel.parts:
        p=p/part
        if p.is_symlink(): raise ValueError('Source symlinks are not inspected')
    if not p.is_file() or p.suffix.lower() not in ALLOWED_SUFFIXES or p.stat().st_size>2_000_000:
        raise ValueError('Unsupported or oversized source file')
    lines=redact_lines(p.read_text(encoding='utf-8'))
    last=min(end,len(lines))
    if start>last: raise ValueError('Line range outside file')
    return {'path':rel.as_posix(),'start':start,'end':last,
            'lines':[{'line':n,'text':lines[n-1]} for n in range(start,last+1)],
            'limitation':'Recognized credential patterns masked; do not use excerpts to find, reconstruct or validate secret values.'}
