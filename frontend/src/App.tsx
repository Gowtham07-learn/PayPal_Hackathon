import { BrowserRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ToastProvider } from "./components/ToastContext";
import { Layout } from "./components/Layout";
import { LandingPage } from "./pages/LandingPage";
import { SecurityArenaPage } from "./pages/SecurityArenaPage";
import { IntentBuilderPage } from "./pages/IntentBuilderPage";
import { ShoppingAgentPage } from "./pages/ShoppingAgentPage";
import { AttackLibraryPage } from "./pages/AttackLibraryPage";
import { SecurityReportsPage } from "./pages/SecurityReportsPage";
import { ArchitecturePage } from "./pages/ArchitecturePage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 5000,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter>
          <Layout>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/arena" element={<SecurityArenaPage />} />
              <Route path="/intent" element={<IntentBuilderPage />} />
              <Route path="/agent" element={<ShoppingAgentPage />} />
              <Route path="/attacks" element={<AttackLibraryPage />} />
              <Route path="/reports" element={<SecurityReportsPage />} />
              <Route path="/architecture" element={<ArchitecturePage />} />
            </Routes>
          </Layout>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  );
}

export default App;
