// トラッカーの保存先。画面側からは doc / collection / onSnapshot だけを使う。
{
  const TABLE = "tracker_docs", COLS = ["meta", "books", "problems", "tasks", "logs"];
  const el = id => document.getElementById(id);
  let sb, docs = new Map(), subs = [], loaded = false, pending = 0, writes = 0, loading = null;
  const key = (c, id) => c + "/" + id;
  const snapDoc = (c, id) => { const d = docs.get(key(c, id)); return { id, exists: !!d, data: () => d, metadata: { fromCache: !loaded } } };
  const snapCol = c => {
    const list = [...docs.keys()].filter(k => k.startsWith(c + "/")).map(k => snapDoc(c, k.slice(c.length + 1)));
    return { docs: list, empty: !list.length, metadata: { fromCache: !loaded } };
  };
  const emit = c => subs.forEach(s => { if (!c || s.c === c) s.next(s.id ? snapDoc(s.c, s.id) : snapCol(s.c)) });

  async function fetchAll() {
    const out = new Map(), size = 1000;
    for (let from = 0; ; from += size) {
      const { data, error } = await sb.from(TABLE).select("collection,id,data").order("collection").order("id").range(from, from + size - 1);
      if (error) throw error;
      data.forEach(r => out.set(key(r.collection, r.id), r.data));
      if (data.length < size) return out;
    }
  }
  // 読み込み中に書き込みがあったら、古い内容で上書きしないように読み直す
  const refresh = () => loading ??= (async () => {
    try {
      for (let i = 0; i < 5; i++) {
        const w = writes, got = await fetchAll();
        if (w === writes && !pending) { docs = got; loaded = true; emit(); return true }
        await new Promise(r => setTimeout(r, 400));
      }
      return true;
    } finally { loading = null }
  })();

  async function change(c, id, value, send) {
    const k = key(c, id), old = docs.get(k);
    writes++; pending++;
    value === undefined ? docs.delete(k) : docs.set(k, value);
    emit(c);
    try { const { error } = await send(); if (error) throw error }
    catch (e) { if (docs.get(k) === value) { old === undefined ? docs.delete(k) : docs.set(k, old); emit(c) } throw e }
    finally { pending-- }
  }
  const ref = (c, id) => ({
    id,
    set: data => change(c, id, data, () => sb.from(TABLE).upsert({ collection: c, id, data, updated_at: new Date().toISOString() }, { onConflict: "user_id,collection,id" })),
    update: patch => change(c, id, { ...docs.get(key(c, id)), ...patch }, () => sb.rpc("tracker_merge", { p_collection: c, p_id: id, p_patch: patch })),
    delete: () => change(c, id, undefined, () => sb.from(TABLE).delete().eq("collection", c).eq("id", id)),
    onSnapshot: next => { subs.push({ c, id, next }); if (loaded) next(snapDoc(c, id)) },
  });
  const api = {
    doc: path => ref(...path.split("/")),
    collection: c => ({ doc: id => ref(c, id || crypto.randomUUID()), onSnapshot: next => { subs.push({ c, next }); if (loaded) next(snapCol(c)) } }),
  };

  function parseBackup(text) {
    const b = JSON.parse(text);
    if (b?.app !== "cfp-tracker" || !Array.isArray(b.docs)) throw new Error("format");
    for (const d of b.docs) if (!COLS.includes(d.collection) || typeof d.id !== "string" || !d.id || !d.data || typeof d.data !== "object" || Array.isArray(d.data)) throw new Error("format");
    return b.docs.map(({ collection, id, data }) => ({ collection, id, data }));
  }

  window.tracker = {
    // ログインが済むと保存先を返す
    async open(onError) {
      const { url, key: k } = window.TRACKER_CONFIG;
      if (!url || !k) { el("loginMsg").textContent = "保存先の設定がまだ終わっていません。"; el("login").hidden = false; return null }
      sb = supabase.createClient(url, k);
      const { data: { session } } = await sb.auth.getSession();
      if (!session) await new Promise(done => {
        el("login").hidden = false;
        el("loginForm").onsubmit = async e => {
          e.preventDefault(); const b = el("loginBtn"); b.disabled = true; el("loginMsg").textContent = "";
          const { error } = await sb.auth.signInWithPassword({ email: el("email").value.trim(), password: el("password").value });
          b.disabled = false;
          if (error) { el("loginMsg").textContent = error.status === 400 ? "メールアドレスかパスワードが違います。" : "ログインできませんでした。通信状態と、Supabaseのプロジェクトが停止していないかを確認してください。"; return }
          el("password").value = ""; done();
        };
      });
      el("login").hidden = true; el("app").hidden = false;
      sb.auth.onAuthStateChange(ev => { if (ev === "SIGNED_OUT") location.reload() });
      const load = () => refresh().catch(onError);
      document.addEventListener("visibilitychange", () => { if (!document.hidden) load() });
      addEventListener("online", load);
      load();
      return api;
    },
    signOut: () => sb.auth.signOut({ scope: "local" }),
    backup: () => JSON.stringify({ app: "cfp-tracker", v: 1, saved: new Date().toISOString(), docs: [...docs].map(([k, data]) => { const i = k.indexOf("/"); return { collection: k.slice(0, i), id: k.slice(i + 1), data } }) }),
    ready: () => loaded,
    isEmpty: () => loaded && !docs.size,
    parseBackup,
    async restore(rows) {
      for (let i = 0; i < rows.length; i += 200) {
        writes++;
        const { error } = await sb.from(TABLE).upsert(rows.slice(i, i + 200), { onConflict: "user_id,collection,id" });
        if (error) throw error;
      }
      await refresh();
    },
  };
}
