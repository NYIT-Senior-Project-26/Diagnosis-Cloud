import { OptionCard } from '@/components/OptionCard';
import { IntakeLayout, Subtitle, Title } from '@/intake/components';

// 2.2 Intake · Stage 1 Chief complaint. People choose how to describe their symptoms: on the
// body map (2.3), which has its own Continue, or in the diagnosis chat (4.2). The Figma frame's
// free-text box, Speak button and "Common symptoms" chips are left out.
export default function ChiefComplaint() {
  return (
    <IntakeLayout step={1} gap={16}>
      <Title>What's bothering you today?</Title>
      <Subtitle>Choose how you’d like to tell us about your symptoms.</Subtitle>

      <OptionCard
        icon="grid"
        title="Pick a body area"
        description="Tap where it hurts on a body map, then answer a few questions about it."
        href="/intake/body-map"
      />
      <OptionCard
        icon="sparkles"
        title="Chat with the AI assistant"
        description="Describe how you feel in your own words, and the assistant will ask follow-up questions."
        href="/chat/diagnosis"
      />
    </IntakeLayout>
  );
}
