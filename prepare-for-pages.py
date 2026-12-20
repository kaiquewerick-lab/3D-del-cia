from pathlib import Path
import json, re, shutil, zipfile

ROOT = Path(__file__).parent
SITE = ROOT / "site"
with zipfile.ZipFile(ROOT / "smartphone-manufacturing-simulation-game.zip") as z:
    if SITE.exists(): shutil.rmtree(SITE)
    SITE.mkdir()
    z.extractall(SITE)

def edit(path, fn):
    p = SITE / path
    p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8")

local_saves = '''import { calcValuation } from "@/lib/engine";
import type { GameState, SaveSummary } from "@/lib/types";
const KEY = "phone_empire_saves_v1";
type Stored = { id: string; slot: string; state: GameState; updatedAt: string };
function read(): Stored[] {
  try { const raw=localStorage.getItem(KEY); if(!raw) return []; const v: unknown=JSON.parse(raw); return Array.isArray(v)?v as Stored[]:[]; }
  catch { return []; }
}
function write(v: Stored[]) { localStorage.setItem(KEY,JSON.stringify(v)); }
function id() { return crypto.randomUUID ? crypto.randomUUID() : "pe-"+Date.now()+"-"+Math.random().toString(36).slice(2); }
export function listLocalGames(): SaveSummary[] {
  return read().sort((a,b)=>b.updatedAt.localeCompare(a.updatedAt)).map(({id,slot,state,updatedAt})=>({
    id,slot,companyName:state.company.name,countryCode:state.company.countryCode,logo:state.company.logo,
    brandColor:state.company.brandColor,day:state.day,level:state.level,score:state.score,
    valuation:calcValuation(state),cash:state.cash,unitsSold:Math.round(state.unitsSoldTotal??0),updatedAt
  }));
}
export function getLocalGame(gameId:string):GameState|null { return read().find(g=>g.id===gameId)?.state??null; }
export function createLocalGame(state:GameState,slot:string):string { const all=read(); const gameId=id(); all.unshift({id:gameId,slot,state,updatedAt:new Date().toISOString()}); write(all); return gameId; }
export function saveLocalGame(gameId:string,state:GameState) { const all=read(); const i=all.findIndex(g=>g.id===gameId); const item={id:gameId,slot:state.company.name,state,updatedAt:new Date().toISOString()}; if(i<0)all.unshift(item);else all[i]=item;write(all); }
export function deleteLocalGame(gameId:string) { write(read().filter(g=>g.id!==gameId)); }
'''
(SITE / "src/lib/local-saves.ts").write_text(local_saves)

def root(s):
    s=s.replace('import type { GameState, SaveSummary } from "@/lib/types";', 'import type { GameState, SaveSummary } from "@/lib/types";' + chr(10) + 'import { createLocalGame, deleteLocalGame, getLocalGame, listLocalGames } from "@/lib/local-saves";')
    s=re.sub(r'  const refreshGames = useCallback\(async \(\) => \{.*?\n  \}, \[\]\);','  const refreshGames = useCallback(async () => { setGames(listLocalGames()); setFetched(true); }, []);',s,count=1,flags=re.S)
    s=re.sub(r'  const loadGame = useCallback\(async \(id: string\) => \{.*?\n  \}, \[\]\);','''  const loadGame = useCallback(async (id: string) => {
    setBusy("Carregando sua empresa…"); setError(null);
    try { const saved=getLocalGame(id); if(!saved) throw new Error("not found"); const st=normalizeState(saved);
      setGameId(id); setInitialState(st); setPhase("game"); window.localStorage.setItem("pe_last_game",id);
    } catch { setError("Não foi possível carregar esse jogo. Ele pode ter sido excluído."); }
    finally { setBusy(null); }
  }, []);''',s,count=1,flags=re.S)
    s=re.sub(r'  const createGame = useCallback\(async \(input: NewGameInput, quality: "baixa" \| "media" \| "alta"\) => \{.*?\n  }, \[\]\);','''  const createGame = useCallback(async (input: NewGameInput, quality: "baixa" | "media" | "alta") => {
    setBusy("Fundando sua empresa…"); setError(null);
    try { const state=newGame(input); state.settings.quality=quality; const id=createLocalGame(state,input.companyName);
      setGameId(id); setInitialState(state); setPhase("game"); window.localStorage.setItem("pe_last_game",id); setGames(listLocalGames());
    } catch { setError("Não foi possível salvar no navegador. Verifique se há espaço disponível."); }
    finally { setBusy(null); }
  }, []);''',s,count=1,flags=re.S)
    s=re.sub(r'  const deleteGame = useCallback\(.*?\n  \);','''  const deleteGame = useCallback(async (id: string) => {
    deleteLocalGame(id); if(gameId===id){setGameId(null);setInitialState(null);setPhase("menu");}
    await refreshGames();
  }, [gameId, refreshGames]);''',s,count=1,flags=re.S)
    return s
edit("src/components/GameRoot.tsx",root)

def provider(s):
    s=s.replace('import type { CategoryId, GameState, SectionId, ToastTone } from "@/lib/types";','import type { CategoryId, GameState, SectionId, ToastTone } from "@/lib/types";' + chr(10) + 'import { saveLocalGame } from "@/lib/local-saves";')
    s=re.sub(r'    async \(snapshot: GameState\) => \{.*?\n    \},\n    \[gameId\],','''    async (snapshot: GameState) => {
      setSaving("saving");
      try { saveLocalGame(gameId,snapshot); setSaving("saved"); } catch { setSaving("error"); }
    },
    [gameId],''',s,count=1,flags=re.S)
    return s
edit("src/components/GameProvider.tsx",provider)

def menu(s):
    s=re.sub(r'    try \{\n      const res = await fetch\("/api/leaderboard"\);.*?\n    \} finally \{\n      setRankingLoading\(false\);\n    \}','    setRanking([]); setRankingLoading(false);',s,count=1,flags=re.S)
    return s.replace("Nenhuma empresa no ranking ainda. Seja o primeiro a fundar um império e deixe sua marca!","O ranking mundial precisa de um servidor online. Nesta versão do GitHub Pages, suas empresas e pontuações ficam salvas somente neste navegador.")
edit("src/components/MainMenu.tsx",menu)
edit("src/components/GameShell.tsx",lambda s:s.replace("☁️ Salvo","💾 Salvo").replace("☁️ Salvando…","💾 Salvando…").replace("☁️ Autosave ativo","💾 Salvamento automático"))
edit("src/app/manifest.ts",lambda s:s.replace('import type { MetadataRoute } from "next";','import type { MetadataRoute } from "next";' + chr(10) + 'export const dynamic = "force-static";').replace('start_url: "/",','start_url: "./",'))
(SITE/"next.config.ts").write_text('''import type { NextConfig } from "next";
const nextConfig: NextConfig = {
  output: "export", trailingSlash: true, images: { unoptimized: true },
  basePath: process.env.GITHUB_PAGES === "true" ? "/3D-del-cia" : "",
  assetPrefix: process.env.GITHUB_PAGES === "true" ? "/3D-del-cia/" : undefined,
};
export default nextConfig;
''')
pkg=SITE/"package.json"; data=json.loads(pkg.read_text()); data["name"]="phone-empire"; pkg.write_text(json.dumps(data,indent=2)+"\n")
shutil.rmtree(SITE/"src/app/api",ignore_errors=True)
shutil.rmtree(SITE/"src/db",ignore_errors=True)
(SITE/"drizzle.config.json").unlink(missing_ok=True)
print("Static source prepared.")
