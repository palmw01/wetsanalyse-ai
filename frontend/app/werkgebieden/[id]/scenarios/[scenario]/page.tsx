import { ScenarioPagina } from "@/components/werkgebieden/ScenarioPagina";

export const metadata = { title: "Juridisch scenario · Wetsanalyse" };

export default async function Pagina({ params }: { params: Promise<{ scenario: string }> }) {
  const { scenario } = await params;
  return <ScenarioPagina key={scenario} scenarioId={scenario} />;
}
