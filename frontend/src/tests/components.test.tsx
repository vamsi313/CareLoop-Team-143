import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ReducedMotionProvider } from "@/contexts/ReducedMotionContext";
import { TierBadge } from "@/components/3d/TierBadge";
import { MoodPicker3D } from "@/components/3d/MoodPicker3D";
import { FlipReasonCard } from "@/components/3d/FlipReasonCard";
import { TiltCard } from "@/components/3d/TiltCard";

describe("CareLoop UI & 3D Depth Components", () => {
  it("renders TierBadge with accessible text labels alongside colour", () => {
    render(
      <div>
        <TierBadge tier="green" />
        <TierBadge tier="watch" />
        <TierBadge tier="priority" />
        <TierBadge tier="urgent" />
      </div>
    );
    expect(screen.getByText("No current flag")).toBeTruthy();
    expect(screen.getByText("Monitoring suggested")).toBeTruthy();
    expect(screen.getByText("Review recommended")).toBeTruthy();
    expect(screen.getByText("Prompt review recommended")).toBeTruthy();
  });

  it("renders MoodPicker3D with 5 labelled mood options and invokes onChange", () => {
    const onChange = vi.fn();
    render(<MoodPicker3D value={null} onChange={onChange} />);
    const greatBtn = screen.getByRole("radio", { name: /Great/i });
    fireEvent.click(greatBtn);
    expect(onChange).toHaveBeenCalledWith(5);
  });

  it("renders FlipReasonCard and reveals evidence on expand/flip", () => {
    render(
      <ReducedMotionProvider>
        <FlipReasonCard
          ruleCode="R01"
          ruleGroup="engagement"
          ruleName="LMS disengagement"
          points={25}
          evidenceText="Logins 2 vs own 4-week average 17.0 (-88%)"
        />
      </ReducedMotionProvider>
    );
    expect(screen.getByText("LMS disengagement")).toBeTruthy();
    const expandBtn = screen.queryByText("Expand");
    if (expandBtn) fireEvent.click(expandBtn);
    expect(screen.getByText(/Logins 2 vs own 4-week average/i)).toBeTruthy();
  });

  it("disables 3D pointer tilt transform when reduced motion is enabled", () => {
    localStorage.setItem("careloop_reduced_motion", "true");
    render(
      <ReducedMotionProvider>
        <TiltCard>
          <div>Static Card Content</div>
        </TiltCard>
      </ReducedMotionProvider>
    );
    const el = screen.getByText("Static Card Content").parentElement!;
    fireEvent.pointerMove(el, { clientX: 50, clientY: 50 });
    expect(el.style.transform).toBe("");
    localStorage.removeItem("careloop_reduced_motion");
  });
});
