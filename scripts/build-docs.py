#!/usr/bin/env python3
"""Build the GitHub Pages docs from repository Markdown."""
import html
import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

import markdown

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'dist'
REPO = 'https://github.com/refactorroom/panda-suite'
SKILLS = [
    ('panda-lead', 'Panda Lead'),
    ('panda-cognitive', 'Panda Cognitive'),
    ('panda-craft', 'Panda Craft'),
    ('panda-logo', 'Panda Logo'),
    ('panda-git', 'Panda Git'),
    ('panda-brainstorm', 'Panda Brainstorm'),
    ('panda-research', 'Panda Research'),
    ('panda-learn', 'Panda Learn'),
    ('panda-requirements', 'Panda Requirements'),
    ('panda-impact', 'Panda Impact'),
    ('panda-plan', 'Panda Plan'),
    ('panda-spec', 'Panda Spec'),
    ('panda-execute', 'Panda Execute'),
    ('panda-test', 'Panda Test'),
    ('panda-debugger', 'Panda Debugger'),
    ('panda-security', 'Panda Security'),
    ('panda-red', 'Panda Red'),
    ('panda-blue', 'Panda Blue'),
    ('panda-perf', 'Panda Perf'),
    ('panda-review', 'Panda Review'),
    ('panda-simplify', 'Panda Simplify'),
    ('panda-refactor', 'Panda Refactor'),
    ('buddhist-method', 'Buddhist Method'),
    ('panda-write', 'Panda Write'),
    ('panda-manual', 'Panda Manual'),
    ('panda-release', 'Panda Release'),
    ('panda-skill-lab', 'Panda Skill Lab'),
    ('panda-setup', 'Panda Setup'),
    ('panda-clean', 'Panda Clean'),
    ('panda-invaris', 'Panda Invaris'),
    ('panda-evaris', 'Panda Evaris'),
]


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / 'site/assets', OUT / 'assets')
    shutil.copy2(ROOT / 'images/branding.png', OUT / 'assets/branding.png')
    (OUT / '.nojekyll').touch()
    usage = (ROOT / 'docs/usage.md').read_text()
    readme = (ROOT / 'README.md').read_text()
    version = json.loads((ROOT / 'plugin.json').read_text())['version']
    pages = {}

    def add(slug, title, source, text=None):
        pages[slug] = (title, source, text if text is not None else (ROOT / source).read_text())

    add('index', 'Welcome', 'site/index.md')
    install = readme.split('## Install from this checkout\n', 1)[1].split('\n## Examples', 1)[0]
    add('installation', 'Installation', 'README.md', '# Install Panda Suite\n\n' + install)
    add('usage', 'Complete usage guide', 'docs/usage.md')
    catalog = '# Find your skill\n\nChoose a specialist directly, or let [Panda Lead](panda-lead.html) select the activities your task needs. Each guide explains when to use the skill, what to provide, how it works, its authorization boundaries, and many copyable example prompts with the results to expect.\n\n'
    catalog += '| Skill | Use it for |\n| --- | --- |\n'
    table = readme.split('| Skill | Use it for |', 1)[1].split('\n\n', 1)[0]
    for line in table.splitlines():
        match = re.match(r'\| `([^`]+)` \| (.+) \|', line)
        if match:
            name, desc = match.groups()
            catalog += f'| [{name}]({name}.html) | {desc} |\n'
    add('skills', 'Skill directory', 'README.md', catalog)
    packaged = {p.parent.name for p in (ROOT / 'skills').glob('*/SKILL.md')}
    assert packaged == {slug for slug, _ in SKILLS}, 'Update the site skill list for the packaged catalog'
    for slug, title in SKILLS:
        if slug in ('panda-red', 'panda-blue'):
            add(slug, title, f'docs/{slug}/README.md')
            continue
        if slug == 'panda-logo':
            add(slug, title, 'docs/panda-logo.md')
            continue
        intro = ('Examples use **standalone Codex** names. For a Codex plugin, use '
                 '`$panda-suite:' + slug + '`; for a Claude Code plugin, use '
                 '`/panda-suite:' + slug + '`. See [all invocation formats](usage.html#invoke-a-skill).\n\n')
        guide = ROOT / 'docs/skills' / (slug + '.md')
        if guide.exists():
            # In-depth guide: keep its H1, then add the selector note.
            heading, rest = guide.read_text().split('\n', 1)
            add(slug, title, guide.relative_to(ROOT).as_posix(), heading + '\n\n' + intro + rest.lstrip('\n') +
                f'\n\n## Skill instructions\n\nRead the [full {title} instructions]({REPO}/blob/dev/skills/{slug}/SKILL.md) in the repository.\n')
            continue
        if slug == 'panda-lead':
            body = usage.split('## Choose a workflow\n', 1)[1].split('\n## Product discovery', 1)[0]
        else:
            match = re.search(r'^### ' + re.escape(title) + r'\n(.*?)(?=^##? |^### |\Z)', usage, re.M | re.S)
            if not match:
                raise ValueError(f'Missing usage section: {title}')
            body = match.group(1)
        add(slug, title, 'docs/usage.md', '# ' + title + '\n\n' + intro + body +
            f'\n\n## Skill instructions\n\nRead the [full {title} instructions]({REPO}/blob/dev/skills/{slug}/SKILL.md) in the repository.\n')
    for slug, title, source in [
        ('routing', 'Workflows and routing', 'docs/routing.md'),
        ('architecture', 'Architecture', 'docs/architecture.md'),
        ('skill-contract', 'Extend the suite', 'docs/skill-contract.md'),
        ('integration', 'Upstream maintenance', 'docs/integration.md'),
        ('verification', 'Verification record', 'docs/verification.md'),
        ('release-v1-1-1', 'Release v1.1.1', 'docs/v1.1.1.md'),
        ('release-v1-2-0', 'Release v1.2.0', 'docs/v1.2.0.md'),
        ('release-v1-6-2', 'Release v1.6.2', 'docs/v1.6.2.md'),
        ('release-v2-0-0', 'Candidate v2.0.0', 'docs/v2.0.0.md'),
        ('release-v1-10-0', 'Release v1.10.0', 'docs/v1.10.0.md'),
        ('release-v1-9-0', 'Release v1.9.0', 'docs/v1.9.0.md'),
        ('release-v1-8-0', 'Release v1.8.0', 'docs/v1.8.0.md'),
        ('release-v1-7-2', 'Release v1.7.2', 'docs/v1.7.2.md'),
        ('release-v1-7-1', 'Release v1.7.1', 'docs/v1.7.1.md'),
        ('release-v1-7-0', 'Release v1.7.0', 'docs/v1.7.0.md'),
        ('release-v1-6-3', 'Release v1.6.3', 'docs/v1.6.3.md'),
        ('release-v1-6-1', 'Release v1.6.1', 'docs/v1.6.1.md'),
        ('release-v1-6-0', 'Release v1.6.0', 'docs/v1.6.0.md'),
        ('release-v1-5-1', 'Release v1.5.1', 'docs/v1.5.1.md'),
        ('release-v1-5-0', 'Release v1.5.0', 'docs/v1.5.0.md'),
        ('release-v1-4-0', 'Release v1.4.0', 'docs/v1.4.0.md'),
        ('release-v1-3-0', 'Release v1.3.0', 'docs/v1.3.0.md'),
        ('notices', 'Source and license notices', 'SOURCE_NOTICES.md'),
        ('thai', 'ภาพรวมภาษาไทย', 'README.th.md'),
        ('maintaining', 'Maintain this site', 'site/maintaining.md'),
    ]:
        add(slug, title, source)
    for team, guide_pages, examples in [
            ('red', ['quickstart', 'command-reference', 'installation', 'workflows', 'troubleshooting'],
             ['scan-codebase', 'recon-project', 'simulate-local', 'bug-bounty']),
            ('blue', ['quickstart', 'command-reference', 'installation', 'workflows', 'troubleshooting', 'scheduling'],
             ['hunt-logs', 'incident-analysis', 'verify-finding', 'intel-cve'])]:
        for slug in guide_pages:
            add(team + '-' + slug, team.title() + ' ' + slug.replace('-', ' '), f'docs/panda-{team}/{slug}.md')
        for slug in examples:
            add(team + '-example-' + slug, team.title() + ' example: ' + slug.replace('-', ' '), f'docs/panda-{team}/examples/{slug}.md')
    source_routes = {source: slug + '.html' for slug, (_, source, _) in pages.items()
                     if slug not in {s for s, _ in SKILLS} | {'skills', 'installation'}}
    source_routes['README.md'] = 'index.html'
    source_routes['docs/usage.md'] = 'usage.html'
    source_routes['docs/panda-logo.md'] = 'panda-logo.html'
    source_routes['docs/panda-red/README.md'] = 'panda-red.html'
    source_routes['docs/panda-blue/README.md'] = 'panda-blue.html'
    for slug, _ in SKILLS:
        source_routes[f'docs/skills/{slug}.md'] = slug + '.html'
    # Generated page links stay relative to the project path on GitHub Pages.
    def url_rewrite(url, source):
        if url.startswith(('#', '/', 'https:', 'http:', 'mailto:', 'data:')):
            return url
        parts = urlsplit(url)
        if parts.path.endswith('.html'):
            return url
        resolved = (ROOT / source).parent.joinpath(parts.path).resolve()
        try:
            path = resolved.relative_to(ROOT).as_posix()
        except ValueError:
            raise ValueError(f'Link outside repository: {source}: {url}')
        frag = '#' + parts.fragment if parts.fragment else ''
        if path == 'README.md' and parts.fragment == 'install-from-this-checkout':
            return 'installation.html'
        if path in source_routes:
            return source_routes[path] + frag
        if path.startswith('images/'):
            return 'assets/' + Path(path).name
        return REPO + '/blob/dev/' + path + frag

    groups = [
        ('Get started', [('index', 'Welcome'), ('installation', 'Installation'), ('skills', 'Skill directory'), ('usage', 'Complete usage guide')]),
        ('Skills', SKILLS),
        ('Project', [('routing', 'Workflows and routing'), ('architecture', 'Architecture'), ('skill-contract', 'Extend the suite'), ('integration', 'Upstream maintenance'), ('verification', 'Verification record'), ('release-v2-0-0', 'Candidate v2.0.0'), ('release-v1-10-0', 'Release v1.10.0'), ('release-v1-9-0', 'Release v1.9.0'), ('release-v1-8-0', 'Release v1.8.0'), ('release-v1-7-2', 'Release v1.7.2'), ('release-v1-7-1', 'Release v1.7.1'), ('release-v1-7-0', 'Release v1.7.0'), ('release-v1-6-3', 'Release v1.6.3'), ('release-v1-6-2', 'Release v1.6.2'), ('release-v1-6-1', 'Release v1.6.1'), ('release-v1-6-0', 'Release v1.6.0'), ('release-v1-5-1', 'Release v1.5.1'), ('release-v1-5-0', 'Release v1.5.0'), ('release-v1-4-0', 'Release v1.4.0'), ('release-v1-3-0', 'Release v1.3.0'), ('release-v1-2-0', 'Release v1.2.0'), ('release-v1-1-1', 'Release v1.1.1'), ('notices', 'Source and licenses'), ('thai', 'ภาษาไทย'), ('maintaining', 'Maintain this site')]),
    ]
    search = []
    template = (ROOT / 'site/template.html').read_text()
    home_template = (ROOT / 'site/home-template.html').read_text()
    for slug, (title, source, content) in pages.items():
        if slug == 'index':
            content = content.replace('{{version}}', html.escape(version)).replace('{{skill_count}}', str(len(SKILLS)))
        md = markdown.Markdown(extensions=['fenced_code', 'tables', 'toc', 'sane_lists'], extension_configs={'toc': {'permalink': False}})
        rendered = md.convert(content)
        rendered = re.sub(r'(href|src)="([^"]+)"', lambda m: m[1] + '="' + html.escape(url_rewrite(html.unescape(m[2]), source), quote=True) + '"', rendered)
        nav = ''
        for group, entries in groups:
            nav += f'<div class="nav-group"><p>{group}</p>'
            for target, label in entries:
                current = ' aria-current="page"' if target == slug else ''
                nav += f'<a href="{target}.html"{current}>{label}</a>'
            nav += '</div>'
        toc = md.toc if len(md.toc_tokens) else ''
        values = {'title': html.escape(title), 'nav': nav, 'toc': toc, 'content': rendered, 'version': html.escape(version), 'source': REPO + '/blob/dev/' + source, 'lang': 'th' if slug == 'thai' else 'en', 'page': slug}
        result = home_template if slug == 'index' else template
        for key, value in values.items():
            result = result.replace('{{' + key + '}}', value)
        (OUT / (slug + '.html')).write_text(result)
        plain = html.unescape(re.sub('<[^>]+>', ' ', rendered))
        search.append({'title': title, 'url': slug + '.html', 'text': re.sub(r'\s+', ' ', plain)})
    (OUT / 'search.json').write_text(json.dumps(search, ensure_ascii=False))
    print(f'Built {len(pages)} pages, including {len(SKILLS)} skill guides, in {OUT}')


if __name__ == '__main__':
    build()
