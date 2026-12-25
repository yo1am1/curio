import { useEffect, useState, type ReactNode } from "react";

import { type AppStores, createAppStores, followOtherTabs, StoresContext } from "./stores";

export function AppStateProvider({
  children,
  stores,
}: {
  children: ReactNode;
  stores?: AppStores;
}) {
  const [value] = useState(() => stores ?? createAppStores());
  useEffect(() => followOtherTabs(value), [value]);
  return <StoresContext.Provider value={value}>{children}</StoresContext.Provider>;
}
