import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { useLocation } from "react-router";

type Flash = { message: string; kind: "success" | "error" };
type ShowOptions = { kind?: Flash["kind"]; afterNavigation?: boolean };
type FlashApi = {
  flash: Flash | null;
  show: (message: string, options?: ShowOptions) => void;
  clear: () => void;
};

const FlashContext = createContext<FlashApi | null>(null);

// 完了などの文言を画面上部に出す。次の画面遷移まで残す。
// 遷移と同時に出すときは afterNavigation を付ける（遷移先で表示され、その次の遷移で消える）
export function FlashProvider({ children }: { children: ReactNode }) {
  const [flash, setFlash] = useState<Flash | null>(null);
  const surviveNext = useRef(false);
  const location = useLocation();

  useEffect(() => {
    if (surviveNext.current) {
      surviveNext.current = false;
      return;
    }
    setFlash(null);
  }, [location.key]);

  const show = useCallback((message: string, options: ShowOptions = {}) => {
    surviveNext.current = options.afterNavigation ?? false;
    setFlash({ message, kind: options.kind ?? "success" });
    if (!options.afterNavigation) window.scrollTo({ top: 0, behavior: "smooth" });
  }, []);
  const clear = useCallback(() => setFlash(null), []);
  const value = useMemo(() => ({ flash, show, clear }), [flash, show, clear]);

  return <FlashContext.Provider value={value}>{children}</FlashContext.Provider>;
}

export function useFlash(): FlashApi {
  const value = useContext(FlashContext);
  if (!value) throw new Error("FlashProvider の外で useFlash が呼ばれた");
  return value;
}

export function FlashMessage() {
  const { flash } = useFlash();
  if (!flash) return null;
  const tone =
    flash.kind === "success"
      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
      : "border-red-200 bg-red-50 text-red-800";
  return (
    <div
      role={flash.kind === "success" ? "status" : "alert"}
      className={`mb-4 rounded-xl border px-4 py-3 text-sm font-medium ${tone}`}
    >
      {flash.message}
    </div>
  );
}
