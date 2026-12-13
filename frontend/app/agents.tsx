import Image from "next/image";
import sahayLogo from "./icon.png";
import { supportAreas, type SupportArea } from "./support";

export function AgentPicker({ onSelect, disabled }: { onSelect: (area: SupportArea) => void; disabled: boolean }) {
  return (
    <nav className="agent-picker" aria-label="Choose a support agent">
      {supportAreas.map((area) => (
        <button
          key={area.id}
          type="button"
          className="agent-choice"
          data-agent={area.id}
          disabled={disabled}
          onClick={() => onSelect(area)}
        >
          <span className="agent-portrait">
            <Image className="agent-art" src={area.mascot} alt="" width={180} height={180} loading="eager" unoptimized />
          </span>
          <span className="agent-name">{area.agentName}</span>
          <span className="agent-topic">{area.label}</span>
        </button>
      ))}
    </nav>
  );
}

export function AgentAvatar({ agent, thinking = false }: { agent?: SupportArea; thinking?: boolean }) {
  return (
    <span className={`agent-avatar${thinking ? " agent-avatar--thinking" : ""}`} data-agent={agent?.id} aria-hidden="true">
      <Image className="agent-art" src={agent?.mascot ?? sahayLogo} alt="" width={54} height={54} unoptimized />
    </span>
  );
}
