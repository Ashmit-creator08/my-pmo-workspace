import { StatePanel } from "@/components/states/StatePanel";

type ModulePlaceholderProps = {
  title: string;
  summary: string;
  phaseHint: string;
};

export function ModulePlaceholder({
  title,
  summary,
  phaseHint,
}: ModulePlaceholderProps) {
  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-4">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">{title}</h2>
        <p className="text-muted-foreground mt-1 max-w-2xl text-sm text-pretty">
          {summary}
        </p>
      </div>
      <StatePanel
        title="Module not available"
        description={`${phaseHint} This route is reserved; it is not presented as a finished capability.`}
      />
    </div>
  );
}
