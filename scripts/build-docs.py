#!/usr/bin/env python3
"""Build the GitHub Pages docs from repository Markdown."""
import html
import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit

import markdown
from catalog import resolve_catalog

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'dist'
REPO = 'https://github.com/refactorroom/panda-suite'

CATALOG = resolve_catalog(ROOT)
SKILLS = [(n, n.replace('-', ' ').title()) for n in CATALOG]


def render_directory(pages):
    groups = json.loads((ROOT / 'site/reader.json').read_text())
    entries = [slug for rows in groups.values() for slug, _, _ in rows]
    if sorted(entries) != sorted(CATALOG):
        raise ValueError('List every catalog skill exactly once in site/reader.json')

    icons = (ROOT / 'site/reader-icons.svg').read_text()
    template = (ROOT / 'site/reader-template.html').read_text()
    panel = (ROOT / 'site/reader-panel.html').read_text()
    navigation, panels = [], []
    for group, rows in groups.items():
        navigation.append(f'<section><h2>{html.escape(group)}</h2>')
        for slug, icon, summary in rows:
            if f'id="icon-{icon}"' not in icons:
                raise ValueError(f'Missing icon for {slug}')
            title, _, guide = pages[slug]
            entry = CATALOG[slug]
            # Reuse a standalone Codex example when the guide provides one.
            examples = re.findall(r'^```[^\n]*\n(\$' + re.escape(slug) +
                                  r'\b.*?)^```', guide, re.M | re.S)
            # The specification guide opens with a Thai example. Prefer its English prompts here.
            prompt = next((text.strip() for text in examples if not re.search('[ก-๙]', text)), '$' + slug)
            navigation.append(
                f'<a class="item" href="#{slug}"><svg aria-hidden="true"><use href="#icon-{icon}"/></svg>'
                f'{html.escape(title)}<svg class="end" aria-hidden="true"><use href="#icon-arrow-right"/></svg></a>')
            panels.append(panel.format(
                slug=slug, icon=icon, group=html.escape(group), title=html.escape(title),
                summary=html.escape(summary), description=html.escape(entry['description']),
                mode=html.escape(entry['metadata']['invocation_mode']),
                heading='Example prompt' if prompt != '$' + slug else 'Skill command',
                prompt=html.escape(prompt)))
        navigation.append('</section>')
    return template.format(icons=icons, count=len(entries), navigation='\n'.join(navigation),
                           panels='\n'.join(panels)), ' '.join(panels)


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
    add('invocation-matrix', 'Invocation matrix', 'docs/invocation-matrix.md')
    add('usage', 'Complete usage guide', 'docs/usage.md')
    add('skills', 'Skill directory', 'site/reader.json', '')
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
        ('release-v2-2-0', 'Release v2.2.0', 'docs/v2.2.0.md'),
        ('validator-distribution', 'Offline validator', 'docs/validator-distribution.md'),
        ('release-v2-1-0', 'Release v2.1.0', 'docs/v2.1.0.md'),
        ('release-v2-0-0', 'Release v2.0.0', 'docs/v2.0.0.md'),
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
        ('Project', [('routing', 'Workflows and routing'), ('architecture', 'Architecture'), ('skill-contract', 'Extend the suite'), ('integration', 'Upstream maintenance'), ('verification', 'Verification record'), ('release-v2-2-0', 'Release v2.2.0'), ('validator-distribution', 'Offline validator'), ('release-v2-1-0', 'Release v2.1.0'), ('release-v2-0-0', 'Release v2.0.0'), ('release-v1-10-0', 'Release v1.10.0'), ('release-v1-9-0', 'Release v1.9.0'), ('release-v1-8-0', 'Release v1.8.0'), ('release-v1-7-2', 'Release v1.7.2'), ('release-v1-7-1', 'Release v1.7.1'), ('release-v1-7-0', 'Release v1.7.0'), ('release-v1-6-3', 'Release v1.6.3'), ('release-v1-6-2', 'Release v1.6.2'), ('release-v1-6-1', 'Release v1.6.1'), ('release-v1-6-0', 'Release v1.6.0'), ('release-v1-5-1', 'Release v1.5.1'), ('release-v1-5-0', 'Release v1.5.0'), ('release-v1-4-0', 'Release v1.4.0'), ('release-v1-3-0', 'Release v1.3.0'), ('release-v1-2-0', 'Release v1.2.0'), ('release-v1-1-1', 'Release v1.1.1'), ('notices', 'Source and licenses'), ('thai', 'ภาษาไทย'), ('maintaining', 'Maintain this site')]),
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
        if slug == 'skills':
            result, rendered = render_directory(pages)
        (OUT / (slug + '.html')).write_text(result)
        plain = html.unescape(re.sub('<[^>]+>', ' ', rendered))
        search.append({'title': title, 'url': slug + '.html', 'text': re.sub(r'\s+', ' ', plain)})
    (OUT / 'search.json').write_text(json.dumps(search, ensure_ascii=False))
    print(f'Built {len(pages)} pages, including {len(SKILLS)} skill guides, in {OUT}')


if __name__ == '__main__':
    build()
