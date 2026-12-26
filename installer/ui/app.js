'use strict';
// mrds66 插件安装器前端控制器
// 原则：所有动态文本一律走 textContent；SVG 图标仅来自本地静态字典；与后端严格经 X-Token 通信。
(() => {
  const TOKEN = document.querySelector('meta[name="mrds-token"]').content;
  const $ = (id) => document.getElementById(id);
  let customProbeUrl = '';

  const ICONS = {
    sun: '<svg class="ico-svg" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>',
    moon: '<svg class="ico-svg" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>',
    app: '<svg class="ico-svg" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="14" rx="3"/><path d="M8 21h8M12 18v3"/></svg>',
    term: '<svg class="ico-svg" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>',
    plug: '<svg class="ico-svg" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22v-5"/><path d="M9 8V2"/><path d="M15 8V2"/><path d="M18 8v5a6 6 0 0 1-12 0V8Z"/></svg>',
    check: '<svg class="ico-svg" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
    warn: '<svg class="ico-svg" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 9v4"/><path d="M12 17h.01"/><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z"/></svg>',
    x: '<svg class="ico-svg" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>',
    download: '<svg class="ico-svg" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>',
    spark: '<svg class="ico-svg" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/></svg>',
    shield: '<svg class="ico-svg" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/></svg>',
    wrench: '<svg class="ico-svg" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76Z"/></svg>',
    trash: '<svg class="ico-svg" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>',
    folder: '<svg class="ico-svg" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>',
    play: '<svg class="ico-svg" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="6 3 20 12 6 21 6 3"/></svg>',
    refresh: '<svg class="ico-svg" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/></svg>',
  };

  function svgEl(name) {
    const t = document.createElement('template');
    t.innerHTML = ICONS[name] || '';
    return t.content.firstChild;
  }

  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k === 'text') el.textContent = v;
      else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? '' : v);
    }
    for (const kid of kids.flat()) if (kid != null) el.append(kid);
    return el;
  }

  const live = (msg) => {
    $('live').textContent = '';
    setTimeout(() => { $('live').textContent = msg; }, 50);
  };

  let toastTimer = null;
  function toast(msg) {
    const el = $('toast');
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 2400);
  }

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      ...opts,
      headers: { 'X-Token': TOKEN, 'Content-Type': 'application/json' },
    });
    return res.json();
  }

  // ---- 主题切换 ----
  const root = document.documentElement;
  function currentTheme() {
    if (root.dataset.theme) return root.dataset.theme;
    return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  function paintThemeBtn() {
    const isDark = currentTheme() === 'dark';
    $('themeBtn').replaceChildren(svgEl(isDark ? 'sun' : 'moon'));
    $('themeBtn').title = isDark ? '切换到浅色模式' : '切换到深色模式';
  }
  const savedTheme = localStorage.getItem('mrds-theme');
  if (savedTheme === 'light' || savedTheme === 'dark') root.dataset.theme = savedTheme;
  paintThemeBtn();
  $('themeBtn').addEventListener('click', () => {
    const next = currentTheme() === 'dark' ? 'light' : 'dark';
    root.dataset.theme = next;
    localStorage.setItem('mrds-theme', next);
    paintThemeBtn();
  });

  // ---- 视图路由 ----
  const VIEWS = ['homeView', 'runView', 'resultView', 'byeView'];
  function showView(name) {
    for (const v of VIEWS) $(v).hidden = v !== name;
    $('rescanBtn').hidden = name !== 'homeView' || !state;
  }

  let state = null;
  let busy = false;
  let clockTimer = null;

  function formatOs(s) {
    const osName = { win: 'Windows', mac: 'macOS', linux: 'Linux' }[s.os] || s.os;
    const arch = (s.arch || '').toUpperCase().replace('AMD64', 'x64').replace('X86_64', 'x64').replace('ARM64', 'ARM64');
    return arch ? `${osName} · ${arch}` : osName;
  }

  function shortPath(p) {
    if (!p) return '';
    const parts = p.split(/[\\/]/).filter(Boolean);
    if (parts.length <= 3) return p;
    return `${parts[0]}\\…\\${parts.slice(-2).join('\\')}`;
  }

  function hostNames() {
    const list = [];
    if (state.captae.installed) list.push('Captae');
    if (state.ytdlp.installed) list.push('yt-dlp');
    return list.join(' 与 ');
  }

  // ---- 1. 自动体检 ----
  async function scan() {
    if (busy) return;
    showView('homeView');
    $('scanSpin').hidden = false;
    $('rescanBtn').disabled = true;
    $('rescanBtn').classList.add('spinning');
    $('heroCard').removeAttribute('data-tone');
    $('heroTag').className = 'state-pill';
    $('heroTag').textContent = '正在体检';
    $('heroTitle').textContent = '正在自动检测你的电脑环境…';
    $('heroSub').textContent = '自动查找 Captae、yt-dlp 与插件状态，全程无需手动操作。';
    $('heroBody').replaceChildren();
    $('toolsSection').hidden = true;
    $('envGrid').replaceChildren(
      h('li', { class: 'tile-skel' }),
      h('li', { class: 'tile-skel' }),
      h('li', { class: 'tile-skel' }),
    );

    try {
      const [r] = await Promise.all([api('/api/status'), sleep(420)]);
      if (!r.ok) throw new Error(r.error || 'status failed');
      state = r.state;
    } catch {
      return offline();
    } finally {
      $('scanSpin').hidden = true;
      $('rescanBtn').disabled = false;
      $('rescanBtn').classList.remove('spinning');
    }

    $('verBadge').textContent = `v${state.version || '1.0.0'}`;
    $('sysBadge').textContent = formatOs(state);
    $('sysBadge').hidden = false;
    $('rescanBtn').hidden = false;

    renderHome();
  }

  function renderHome() {
    renderEnvTiles();
    renderHero();
    renderTools();
  }

  function envTile({ icon, name, badge, tone, meta, fullPath, sub, actionEl }) {
    return h('li', { class: 'env-tile' },
      h('div', { class: 'env-tile-top' },
        h('span', { class: 'env-ico ' + tone }, svgEl(icon)),
        h('span', { class: 'status-tag ' + tone, text: badge }),
      ),
      h('div', {},
        h('div', { class: 'env-name', text: name }),
        h('div', { class: 'env-meta', title: fullPath || meta, text: meta }),
      ),
      h('div', { class: 'env-foot' },
        h('span', { class: 'env-sub', text: sub || '' }),
        actionEl || null,
      ),
    );
  }

  function renderEnvTiles() {
    const { captae: c, ytdlp: y, plugin: p } = state;

    const capTile = envTile({
      icon: 'app',
      name: 'Captae 桌面版',
      badge: !c.installed ? '未安装' : c.running ? '运行中' : '已安装',
      tone: c.installed ? 'ok' : 'none',
      meta: c.installed ? shortPath(c.path) : '图形界面视频下载器（新手首选）',
      fullPath: c.path,
      sub: c.installed ? (c.version ? `版本 v${c.version}` : '已检测到程序') : '可一键自动安装',
    });

    const ytTile = envTile({
      icon: 'term',
      name: 'yt-dlp 命令行',
      badge: y.installed ? '已安装' : '未安装',
      tone: y.installed ? 'ok' : 'none',
      meta: y.installed ? shortPath(y.path) : '适合终端或脚本用户',
      fullPath: y.path,
      sub: y.installed ? (y.version ? `版本 ${y.version}` : '已检测到命令') : '可选，非必需',
    });

    const openDirBtn = p.installed
      ? h('button', { class: 'mini-btn', type: 'button', title: p.path, onclick: openPluginDir }, svgEl('folder'), '目录')
      : null;

    const plugTile = envTile({
      icon: 'plug',
      name: '每日大赛插件',
      badge: !p.installed ? '未安装' : p.current ? '已是最新' : '可更新',
      tone: !p.installed ? 'none' : p.current ? 'ok' : 'warn',
      meta: p.installed ? shortPath(p.path) : '与 Captae / yt-dlp 共用目录',
      fullPath: p.path || p.targetDir,
      sub: !p.installed ? '装一次双方共用' : p.current ? `v${state.version || '1.0.0'} 校验一致` : '发现本地新版',
      actionEl: openDirBtn,
    });

    $('envGrid').replaceChildren(capTile, ytTile, plugTile);
  }

  function flowList(steps) {
    return h('ol', { class: 'flow-strip' },
      steps.map((txt, idx) => h('li', {}, h('span', { class: 'flow-num', text: String(idx + 1) }), txt)),
    );
  }

  function primaryCta(iconName, label, hint, onClick) {
    return h('button', { class: 'btn primary', type: 'button', onclick: onClick },
      svgEl(iconName),
      h('span', { text: label }),
      hint ? h('span', { class: 'btn-hint', text: hint }) : null,
    );
  }

  function copyCmdRow(cmd) {
    const btn = h('button', { class: 'mini-btn', type: 'button', text: '复制' });
    btn.addEventListener('click', () => copyText(cmd, btn));
    return h('div', { class: 'cmd-row' }, h('code', { text: cmd }), btn);
  }

  function renderHero() {
    const { captae: c, ytdlp: y, plugin: p } = state;
    const hasHost = c.installed || y.installed;
    const card = $('heroCard');
    const tag = $('heroTag');
    const body = $('heroBody');

    if (!hasHost) {
      card.dataset.tone = 'accent';
      tag.className = 'state-pill';
      tag.textContent = p.installed ? '插件已预装 · 推荐安装下载器' : '新手一键方案';
      const isWin = state.os === 'win';
      const isMac = state.os === 'mac';
      $('heroTitle').textContent = p.installed ? '插件已就位，再装一个 Captae 就能用' : '还没检测到下载器，推荐一键装好 Captae 和插件';
      $('heroSub').textContent = isWin
        ? '自动下载 x64 官方安装包并校验 SHA256，弹出安装向导完成后自动写入插件并验证。'
        : isMac
          ? '自动下载匹配芯片架构的 Captae dmg、校验 SHA256 并装入应用程序目录（无需手动拖拽），随后写入插件。'
          : '自动下载匹配架构的官方包并校验 SHA256：优先把 AppImage 安装到用户目录（无需管理员权限）并创建菜单入口，随后写入插件。';
      const installStep = isWin ? '完成官方安装向导' : isMac ? '安装到应用程序目录' : '安装 AppImage 到用户目录';
      body.replaceChildren(
        h('div', { class: 'stack' },
          flowList(['下载并校验 Captae', installStep, '写入每日大赛插件', '自动验证生效']),
          primaryCta('download', '一键安装 Captae + 每日大赛插件', '约 1 分钟', () => runJob('install-captae')),
        ),
      );
      live('检测完成：未发现下载器，推荐安装 Captae 与插件');
      return;
    }

    if (!p.installed) {
      card.dataset.tone = 'accent';
      tag.className = 'state-pill';
      tag.textContent = '推荐操作';
      $('heroTitle').textContent = `还差一步：为 ${hostNames()} 安装插件`;
      $('heroSub').textContent = '插件会写入标准共用目录，不会改动你的下载器本体，装完自动做一次连通性验证。';
      const preview = ['写入每日大赛插件'];
      if (c.installed) preview.push('验证 Captae 识别');
      if (y.installed) preview.push('验证 yt-dlp 加载');
      body.replaceChildren(
        h('div', { class: 'stack' },
          flowList(preview),
          primaryCta('spark', `立即安装插件`, '约 5 秒', () => runJob('install-plugin')),
        ),
      );
      live('检测完成：已找到下载器，建议立即安装插件');
      return;
    }

    if (!p.current) {
      card.dataset.tone = 'warn';
      tag.className = 'state-pill warn';
      tag.textContent = '发现新版本';
      $('heroTitle').textContent = `插件有新版本（v${state.version || '1.0.0'}），点一下就能更新`;
      $('heroSub').textContent = '仅覆盖插件目录中的文件，不会影响 Captae / yt-dlp 的设置和下载记录。';
      body.replaceChildren(
        primaryCta('refresh', '一键更新每日大赛插件', '约 5 秒', () => runJob('install-plugin')),
      );
      live('检测完成：插件有可用更新');
      return;
    }

    // 全部就绪
    card.dataset.tone = 'ok';
    tag.className = 'state-pill ok';
    tag.textContent = '全部就绪';
    $('heroTitle').textContent = '一切就绪，可以直接下载 mrds66 视频了';
    $('heroSub').textContent = `已为 ${hostNames()} 配好最新版每日大赛插件。`;

    const guide = buildUsageGuide();
    let mainBtn;
    if (c.installed) {
      mainBtn = primaryCta(
        c.running ? 'refresh' : 'play',
        c.running ? '重启 Captae（确保插件生效）' : '立即打开 Captae',
        c.running ? '正在运行' : '桌面端',
        () => launchCaptae(c.running),
      );
    } else {
      mainBtn = primaryCta('shield', '运行一次连通性体检', '验证可用', () => runJob('verify'));
    }

    body.replaceChildren(h('div', { class: 'stack' }, guide, mainBtn));
    live('检测完成：一切就绪');
  }

  function buildUsageGuide() {
    const items = [];
    if (state.captae.installed) {
      items.push(h('div', { class: 'guide-item' },
        h('strong', { text: '在 Captae 中使用' }),
        h('span', { class: 'muted', text: '复制当前可访问的 mrds66 帖子链接粘贴进 Captae 即可。刚装好插件若提示不支持，可点下方按钮重启 Captae 桌面进程（只重启窗口程序，不动后台服务）。' }),
      ));
    }
    if (state.ytdlp.installed) {
      items.push(h('div', { class: 'guide-item' },
        h('strong', { text: '在 yt-dlp 命令行中使用' }),
        copyCmdRow('yt-dlp "粘贴 mrds66 视频链接"'),
        h('span', { class: 'muted small', text: '用 -F 查看格式列表（应能看到 h264 与 h265），也可直接用 -f h264 或 -f h265 选流。' }),
      ));
    }
    if (state.plugin.installed) {
      const input = h('input', {
        class: 'probe-input',
        type: 'url',
        placeholder: 'https://…/archives/123456/ （当前能打开的帖子或镜像链接）',
      });
      input.value = customProbeUrl;
      input.addEventListener('input', () => { customProbeUrl = input.value.trim(); });
      const btn = h('button', { class: 'mini-btn', type: 'button', text: '测试链接' });
      btn.addEventListener('click', () => {
        const u = input.value.trim();
        if (u && !/^https?:\/\/[^\s]{1,2000}$/i.test(u)) {
          return toast('请输入以 http:// 或 https:// 开头的合法链接');
        }
        customProbeUrl = u;
        runJob('verify', u);
      });
      items.push(h('div', { class: 'guide-item' },
        h('strong', { text: '指定链接测试（可选）' }),
        h('div', { class: 'cmd-row' }, input, btn),
        h('span', { class: 'muted small', text: '主站域名常换；测试链接留空会自动尝试内置候选链接，填入自定义链接则直接测该地址。' }),
      ));
    }
    return h('div', { class: 'guide-box' }, items);
  }

  function toolButton({ icon, title, desc, onClick, danger }) {
    let timer = null;
    const titleEl = h('strong', { text: title });
    const descEl = h('small', { text: desc });
    const btn = h('button', { class: 'tool-btn' + (danger ? ' danger' : ''), type: 'button' },
      h('span', { class: 'tool-ico' }, svgEl(icon)),
      h('span', {}, titleEl, descEl),
      h('span', { class: 'tool-go', 'aria-hidden': 'true', text: '›' }),
    );
    btn.addEventListener('click', () => {
      if (!danger) return onClick();
      if (btn.classList.contains('arming')) {
        clearTimeout(timer);
        btn.classList.remove('arming');
        return runJob('uninstall');
      }
      btn.classList.add('arming');
      titleEl.textContent = '确认卸载？再点一次执行';
      descEl.textContent = '4 秒内未再次点击将自动取消';
      timer = setTimeout(() => {
        btn.classList.remove('arming');
        titleEl.textContent = title;
        descEl.textContent = desc;
      }, 4000);
    });
    return btn;
  }

  function renderTools() {
    const { captae: c, ytdlp: y, plugin: p } = state;
    const hasHost = c.installed || y.installed;
    const items = [];

    if (!c.installed && hasHost) {
      items.push(toolButton({
        icon: 'download',
        title: '安装 Captae 桌面版',
        desc: '想要图形界面？自动下载官方版并同步插件',
        onClick: () => runJob('install-captae'),
      }));
    }
    if (!hasHost) {
      items.push(toolButton({
        icon: 'plug',
        title: p.installed ? '重新写入插件' : '先只预装插件',
        desc: '暂不装 Captae，之后装任何下载器自动生效',
        onClick: () => runJob('install-plugin'),
      }));
    }
    if (p.installed && hasHost) {
      items.push(toolButton({
        icon: 'shield',
        title: '测试 mrds66 连通性',
        desc: '实测 Captae / yt-dlp 能否正确解析站点',
        onClick: () => runJob('verify'),
      }));
    }
    if (p.installed && p.current) {
      items.push(toolButton({
        icon: 'wrench',
        title: '重新安装插件（修复）',
        desc: '重新覆盖插件文件并跑一遍完整验证',
        onClick: () => runJob('install-plugin'),
      }));
    }
    if (p.installed) {
      items.push(toolButton({
        icon: 'trash',
        title: '卸载每日大赛插件',
        desc: '只移除插件目录，不碰 Captae 与 yt-dlp',
        danger: true,
      }));
    }

    $('toolsSection').hidden = items.length === 0;
    $('toolsList').replaceChildren(...items.map((b) => h('li', {}, b)));
  }

  // ---- 快捷本地操作 ----
  async function launchCaptae(restart) {
    toast(restart ? '正在重启 Captae…' : '正在启动 Captae…');
    try {
      const r = await api('/api/launch-captae', { method: 'POST', body: JSON.stringify({ restart: !!restart }) });
      if (!r.ok) return toast(r.error || '启动失败');
      toast(restart ? 'Captae 已重启 ✓' : '已启动 Captae ✓');
      setTimeout(async () => {
        try {
          const st = await api('/api/status');
          if (st.ok) { state = st.state; if (!$('homeView').hidden) renderHome(); }
        } catch { /* ignore */ }
      }, 1500);
    } catch {
      offline();
    }
  }

  async function openPluginDir() {
    try {
      const r = await api('/api/open-dir', { method: 'POST', body: '{}' });
      if (!r.ok) return toast(r.error || '无法打开目录');
      toast('已打开插件目录');
    } catch {
      offline();
    }
  }

  async function copyText(text, btn) {
    try {
      await navigator.clipboard.writeText(text);
      if (btn) {
        const prev = btn.textContent;
        btn.textContent = '已复制 ✓';
        setTimeout(() => { btn.textContent = prev; }, 1600);
      }
      toast('已复制到剪贴板');
    } catch {
      toast('复制失败，请手动选中复制');
    }
  }

  // ---- 2. 执行任务与步骤条 ----
  const stepEls = new Map();
  let totalSteps = 1;

  async function runJob(action, probeUrl = '') {
    if (busy) return;
    busy = true;
    const titles = {
      'install-captae': '正在安装 Captae 和每日大赛插件',
      'install-plugin': '正在安装每日大赛插件',
      verify: '正在验证 mrds66 连通性',
      uninstall: '正在卸载每日大赛插件',
    };
    const title = titles[action] || '正在处理…';
    showView('runView');
    $('runTitle').textContent = title;
    $('runSub').textContent = '后台自动执行中，每一步完成后会自动推进。';
    $('runCount').textContent = '准备中';
    $('runClock').textContent = '00:00';
    $('runBar').value = 0;
    $('runBar').max = 1;
    $('smartTip').hidden = true;
    $('steps').replaceChildren();
    $('logPre').textContent = '';
    $('logBox').open = false;
    stepEls.clear();
    live(title);

    const t0 = Date.now();
    clearInterval(clockTimer);
    clockTimer = setInterval(() => {
      const sec = Math.floor((Date.now() - t0) / 1000);
      $('runClock').textContent = `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;
    }, 500);

    let id;
    try {
      const body = probeUrl ? { action, probeUrl } : { action };
      const r = await api('/api/run', { method: 'POST', body: JSON.stringify(body) });
      if (!r.ok) throw new Error(r.error || '无法启动任务');
      id = r.id;
    } catch (e) {
      clearInterval(clockTimer);
      busy = false;
      if (e instanceof TypeError) return offline();
      return finish(action, 'fail', e.message);
    }

    pollJob(action, id);
  }

  function buildSteps(planItems) {
    stepEls.clear();
    totalSteps = Math.max(1, planItems.length);
    $('runBar').max = totalSteps;
    $('runBar').value = 0;
    $('runCount').textContent = `第 0 / ${totalSteps} 步`;

    const nodes = planItems.map((item) => {
      const idx = item.indexOf('=');
      const sid = item.slice(0, idx);
      const label = item.slice(idx + 1);
      const el = h('li', { 'data-st': 'pending' },
        h('span', { class: 'step-dot', 'aria-hidden': 'true' }),
        h('div', {},
          h('div', { class: 's-label', text: label }),
          h('div', { class: 's-msg', text: '等待中' }),
        ),
      );
      stepEls.set(sid, el);
      return el;
    });
    $('steps').replaceChildren(...nodes);
  }

  function setStep(sid, st, msg) {
    const el = stepEls.get(sid);
    if (!el) return;
    el.dataset.st = st;
    const holder = el.firstChild;
    if (st === 'run') {
      holder.replaceWith(h('progress', { class: 'spin', 'aria-label': '进行中' }));
    } else {
      const dot = h('span', { class: 'step-dot ' + st, 'aria-hidden': 'true' });
      if (st === 'ok') dot.append(svgEl('check'));
      else if (st === 'warn') dot.append(svgEl('warn'));
      else if (st === 'fail') dot.append(svgEl('x'));
      holder.replaceWith(dot);
    }
    if (msg != null) el.querySelector('.s-msg').textContent = msg;
    if ((sid === 'captae-install' || sid === 'captae-setup') && state?.os === 'win') {
      $('smartTip').hidden = st !== 'run';
    }
  }

  async function pollJob(action, id) {
    let since = 0, fails = 0, endStatus = null, runningId = null, doneCount = 0;
    for (;;) {
      let r;
      try {
        r = await api(`/api/job?id=${encodeURIComponent(id)}&since=${since}`);
        fails = 0;
      } catch {
        if (++fails >= 4) {
          clearInterval(clockTimer);
          busy = false;
          return offline();
        }
        await sleep(600);
        continue;
      }
      if (!r.ok) {
        clearInterval(clockTimer);
        busy = false;
        return finish(action, 'fail', r.error);
      }
      since = r.next;
      for (const line of r.lines) {
        $('logPre').append(line + '\n');
        $('logPre').scrollTop = $('logPre').scrollHeight;
        const [kind, ...rest] = line.split('|');
        if (kind === 'PLAN') {
          buildSteps(rest);
        } else if (kind === 'STEP') {
          runningId = rest[0];
          setStep(runningId, 'run', '正在执行…');
          $('runCount').textContent = `第 ${Math.min(doneCount + 1, totalSteps)} / ${totalSteps} 步`;
        } else if (kind === 'DONE') {
          const st = { ok: 'ok', warn: 'warn', fail: 'fail' }[rest[1]] || 'ok';
          setStep(rest[0], st, rest.slice(2).join('|'));
          doneCount++;
          $('runBar').value = doneCount;
          $('runCount').textContent = `第 ${doneCount} / ${totalSteps} 步`;
        } else if (kind === 'LOG' && runningId && stepEls.get(runningId)?.dataset.st === 'run') {
          stepEls.get(runningId).querySelector('.s-msg').textContent = rest.join('|');
        } else if (kind === 'END') {
          endStatus = rest[0];
        }
      }
      if (r.done) break;
      await sleep(500);
    }

    clearInterval(clockTimer);
    busy = false;
    const finalSt = endStatus || 'fail';
    if (!endStatus) $('logPre').append('后台提前退出，未收到结束信号。\n');
    finish(action, finalSt);
  }

  // ---- 3. 结果视图 ----
  async function finish(action, st, errMsg) {
    try {
      const r = await api('/api/status');
      if (r.ok) state = r.state;
    } catch {
      return offline();
    }

    showView('resultView');
    const tone = { ok: 'ok', warn: 'warn', fail: 'bad' }[st] || 'bad';
    const iconName = { ok: 'check', warn: 'warn', fail: 'x' }[st] || 'x';

    const copyMap = {
      'install-plugin': {
        ok: ['插件安装完成', '每日大赛插件已写入共用目录并通过在线解析验证。'],
        warn: ['插件已装好，在线验证有提示', '若提示链接 403/503 或未返回流，通常是测试链接失效或当前网络被拦截；可在下方「指定链接测试」填入当前能打开的链接复检。'],
        fail: ['插件安装未完成', errMsg || '下方日志里有具体报错，可以直接重试。'],
      },
      'install-captae': {
        ok: ['Captae 与插件全部装好', '桌面端下载器和每日大赛插件已就绪，可以直接用了。'],
        warn: ['基本就绪，有一项提醒待确认', '可查看下方步骤日志确认是安装向导未完成还是在线测试链接不可用；随后可点「立即打开 Captae」直接测试。'],
        fail: ['安装未能完成', errMsg || '可能是网络中断或下载校验失败，随时可以重试。'],
      },
      verify: {
        ok: ['连通性体检通过', '插件已正确加载，并成功识别测试链接。'],
        warn: ['体检有提醒项', '插件文件已存在，但测试链接未全部通过在线解析；若是域名轮换或网络拦截，可在下方填入当前可用链接再测。'],
        fail: ['体检未通过', errMsg || '请先确认插件已安装，再查看下方日志。'],
      },
      uninstall: {
        ok: ['已卸载每日大赛插件', '只移除了插件本身，Captae 和 yt-dlp 完好无损。'],
        warn: ['卸载完成（有提示）', '可展开日志查看详情。'],
        fail: ['卸载失败', errMsg || '请检查文件是否正被占用，然后重试。'],
      },
    };
    const [title, desc] = (copyMap[action] && copyMap[action][st]) || ['操作结束', ''];

    $('resultBanner').replaceChildren(
      h('span', { class: 'result-ico ' + tone }, svgEl(iconName)),
      h('div', {},
        h('h2', { id: 'resultTitle', text: title }),
        h('p', { class: 'muted', text: desc }),
      ),
    );
    live(title);

    // 刷新后的状态速览
    const { captae: c, ytdlp: y, plugin: p } = state;
    $('resultSummary').replaceChildren(
      h('li', {}, h('span', { class: 'mini-dot ' + (c.installed ? 'ok' : '') }), `Captae：${c.installed ? '已安装' : '未安装'}`),
      h('li', {}, h('span', { class: 'mini-dot ' + (y.installed ? 'ok' : '') }), `yt-dlp：${y.installed ? '已安装' : '未安装'}`),
      h('li', {}, h('span', { class: 'mini-dot ' + (!p.installed ? '' : p.current ? 'ok' : 'warn') }), `每日大赛插件：${!p.installed ? '未安装' : p.current ? '已是最新' : '有更新'}`),
    );

    const next = $('resultNext');
    next.replaceChildren();

    if (st !== 'fail' && action !== 'uninstall') {
      const hasHost = c.installed || y.installed;
      next.append(h('h3', { text: '接下来怎么做' }));
      if (hasHost) {
        next.append(buildUsageGuide());
        if (c.installed) {
          next.append(
            h('button', {
              class: 'btn',
              type: 'button',
              onclick: () => launchCaptae(c.running),
            }, svgEl(c.running ? 'refresh' : 'play'), c.running ? '一键重启 Captae（让插件立即生效）' : '立即打开 Captae'),
          );
        }
      } else {
        next.append(h('p', { class: 'muted', text: '插件已经预装到标准目录。装好 Captae 或 yt-dlp 后无需再次运行安装，直接就能识别 mrds66.com。' }));
      }
    }

    const logText = $('logPre').textContent.trim();
    if (logText) {
      const copyBtn = h('button', { class: 'mini-btn', type: 'button', text: '复制日志' });
      copyBtn.addEventListener('click', () => copyText(logText, copyBtn));
      next.append(
        h('details', { class: 'logbox', open: st === 'fail' },
          h('summary', { text: st === 'fail' ? '查看报错日志' : '查看本次执行日志' }),
          h('div', { class: 'log-inner' },
            h('div', { class: 'log-toolbar' }, h('span', { class: 'muted small', text: '完整步骤输出' }), copyBtn),
            h('pre', { text: logText }),
          ),
        ),
      );
    }

    if (st === 'fail') {
      next.append(h('p', { class: 'muted small' },
        '仍然无法解决？点击上方「复制日志」后反馈到 ',
        h('a', { href: 'https://github.com/Yabuki0707/yt-dlp-mrds66/issues', target: '_blank', rel: 'noopener', text: 'GitHub Issues' }),
        '。',
      ));
    }

    const btns = $('resultBtns');
    if (st === 'fail') {
      btns.replaceChildren(
        h('button', { class: 'btn primary', type: 'button', text: '重新尝试', onclick: () => runJob(action, customProbeUrl) }),
        h('button', { class: 'btn', type: 'button', text: '返回首页', onclick: scan }),
      );
    } else {
      btns.replaceChildren(
        h('button', { class: 'btn primary', type: 'button', text: '完成并关闭', onclick: quit }),
        h('button', { class: 'btn', type: 'button', text: '返回首页', onclick: scan }),
      );
    }
  }

  async function quit() {
    try { await api('/api/quit', { method: 'POST', body: '{}' }); } catch { /* 后台已退出 */ }
    showView('byeView');
    $('rescanBtn').hidden = true;
    live('已完成，可以关闭此窗口');
    window.close();
  }

  function offline() {
    $('offline').hidden = false;
    $('scanSpin').hidden = true;
  }

  const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));

  $('rescanBtn').addEventListener('click', scan);
  $('copyRunLog').addEventListener('click', () => copyText($('logPre').textContent, $('copyRunLog')));
  addEventListener('pagehide', () => navigator.sendBeacon('/api/bye?t=' + encodeURIComponent(TOKEN)));

  scan();
})();
