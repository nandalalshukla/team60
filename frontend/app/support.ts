export const supportAreas = [
  {
    id: "mental_wellbeing",
    label: "Mental wellbeing",
    agentName: "Pip",
    mascot: "/agents/mental-wellbeing.webp",
    prompt: "What’s been weighing on you lately? Share as much as you feel comfortable with.",
    options: ["I feel overwhelmed", "I feel lonely", "I’d like to speak to someone"],
    pattern: /\b(stress\w*|anxious|anxiety|overwhelmed|lonely|homesick\w*|depress\w*|low mood|mental health|sleep|counsell?or|counselling)\b/i,
    nextStep: "You can contact your university’s student counselling or wellbeing team and ask how to arrange a first appointment. You can start by saying what’s been difficult and what kind of support you’d like.",
  },
  {
    id: "academics",
    label: "Academics",
    agentName: "Quill",
    mascot: "/agents/academics.webp",
    prompt: "Is this about classes, coursework, or exams? Tell me what you’re trying to sort out.",
    options: ["An exam or result", "An assignment deadline", "Attendance or classes"],
    pattern: /\b(exams?|assignments?|class(?:es)?|attendance|grades?|results?|coursework|professor)\b/i,
    nextStep: "Your department office or academic adviser can explain the process for your course. If you’re asking about an exam or results, start with the exam office. Include the course name and any upcoming deadline when you reach out.",
  },
  {
    id: "health",
    label: "Health",
    agentName: "Minti",
    mascot: "/agents/health.webp",
    prompt: "Are you looking for the campus clinic, help getting an appointment, or other health services?",
    options: ["Find the campus clinic", "Book an appointment"],
    pattern: /\b(clinic|doctor|fever|injur\w*|sick|health|hospital|illness)\b/i,
    nextStep: "Look for student health services on your university website. The campus clinic can confirm its hours, appointment process, and where to go if the clinic is closed.",
  },
  {
    id: "finance",
    label: "Finance",
    agentName: "Penny",
    mascot: "/agents/finance.webp",
    prompt: "What would you like help with? We can start with fees, scholarships, or something else.",
    options: ["A fee payment", "Scholarships or financial aid", "A refund"],
    pattern: /\b(fees?|scholarships?|payment|refund|loans?|financ\w*|tuition|money)\b/i,
    nextStep: "The student accounts office is a good starting point for payments and refunds. For scholarships or help with fees, ask the financial aid office about available options and deadlines.",
  },
  {
    id: "accommodation",
    label: "Accommodation",
    agentName: "Nook",
    mascot: "/agents/accommodation.webp",
    prompt: "Is this about where you live now, or finding somewhere to stay?",
    options: ["Report a room issue", "Find student housing"],
    pattern: /\b(hostel|housing|dorm|accommodation|roommate|warden|rent|water|wifi|wi-fi|maintenance)\b/i,
    nextStep: "Your residence office can help with room issues and explain how to report maintenance. If you’re looking for a place to stay, ask the accommodation office about availability and application dates.",
  },
] as const;

export type SupportArea = (typeof supportAreas)[number];
export type Domain = SupportArea["id"];

export type Contact = {
  name: string;
  role?: string;
  department?: string;
  phone?: string;
  email?: string;
  office_location?: string;
  hours?: string;
  what_to_bring?: string;
};

export type ChatReply = {
  text: string;
  reply_type: "followup" | "answer" | "info" | "crisis" | "clarify" | "fallback";
  domain?: Domain | null;
  quick_replies?: readonly string[];
  // label -> value of each backend chip (e.g. "Ask in Finance" -> "switch:finance").
  actions?: Record<string, string>;
  contacts?: Contact[];
  schemes?: {
    name: string;
    benefit?: string;
    eligibility?: string;
    reason?: string;
    deadline?: string;
  }[];
  places?: {
    name: string;
    distance?: string;
    rent?: string;
    specialty?: string;
    phone?: string;
    maps_url?: string;
  }[];
  crisis?: { helplines?: { name: string; number: string; available_hours?: string }[] } | null;
  draft?: string | null;
};

export const emergencyMessage = "If you or someone else is in immediate danger, contact your local emergency services now.";
export const safetyChoices = ["I’m safe", "I’m not safe"];

export function getSupportArea(domain?: Domain | null) {
  return supportAreas.find((area) => area.id === domain);
}

export function normalizeReply(text: string) {
  return text.trim().toLowerCase().replaceAll("’", "'");
}

export function getPreviewReply(text: string, selectedDomain: Domain | null, previous?: ChatReply): ChatReply {
  const normalized = normalizeReply(text);

  if (normalized === "i'm safe" && previous?.reply_type === "crisis") {
    return {
      text: "Thank you for telling me. If you can, let someone you trust know how you’re feeling. Your university’s student counselling team can help you find ongoing support.",
      reply_type: "answer",
      domain: "mental_wellbeing",
    };
  }

  const urgent = /\b(suicid\w*|self[- ]harm|(?:kill|hurt|harm) myself|end (?:it all|my life)|(?:do not|don't) want to (?:live|wake up)|no reason to live|wish i could (?:disappear|die)|chest pain|(?:cannot|can't) breathe|heavy bleeding)\b/i;
  if (previous?.reply_type === "crisis" || normalized === "i'm not safe" || urgent.test(normalized)) {
    return {
      text: "You deserve support right now. If you can, tell someone you trust what’s happening and ask them to stay with you. Are you safe right now?",
      reply_type: "crisis",
      quick_replies: safetyChoices,
    };
  }

  const area = getSupportArea(selectedDomain)
    ?? supportAreas.find((item) => item.pattern.test(text))
    ?? getSupportArea(previous?.domain);

  const question = normalized.replace(/[^a-z0-9 ]+/g, "").replace(/^(hi|hey|hello) /, "");
  if (/^(who (are|r) (you|u)|what are you|whats? your name|what is your name|introduce yourself|tell me about yourself|are you (an? )?(ai|bot|human)|what can you (do|help (me )?with)|how can you help( me)?|what (kind of )?(help|support) do you (offer|provide)|what are your (features|capabilities)|what is (sahay|this app|this chat))(( and)? (what can you do|how can you help( me)?))?( please)?$/.test(question)) {
    const introduction = area
      ? `I’m ${area.agentName}, a Sahay guide for ${area.label.toLowerCase()}. I can listen and help you work out a next step.`
      : "I’m Sahay, your AI student support guide. I can help with wellbeing, academics, health, finances, and accommodation.";
    return {
      text: `${introduction} You can type, dictate, or listen to replies. A connected campus API also supports attachments and campus resources. What would you like help with?`,
      reply_type: "info",
      domain: area?.id,
    };
  }

  if (!area) {
    return {
      text: "Thanks for sharing that. Which area of student support feels closest to what you need?",
      reply_type: "clarify",
    };
  }

  if (area.id === "mental_wellbeing" && previous?.text.endsWith(area.prompt)) {
    return {
      text: "I’m glad you told me. We can take this at your pace. Would it help to talk about what feels hardest right now, or think through a small next step together?",
      reply_type: "followup",
      domain: area.id,
    };
  }

  if (previous?.domain === area.id && previous.reply_type === "followup") {
    return { text: area.nextStep, reply_type: "answer", domain: area.id };
  }

  return { text: area.prompt, reply_type: "followup", domain: area.id, quick_replies: area.options };
}

// The backend's ChatResponse (backend/docs/CONTRACT.md), before it is mapped onto ChatReply.
type ApiReply = Omit<ChatReply, "quick_replies" | "schemes" | "places" | "crisis"> & {
  quick_replies?: { label: string; value: string }[];
  schemes?: { scheme: { name: string; benefit?: string; deadline?: string | null }; status: string; reason?: string }[];
  places?: { name: string; detail?: string; distance_km?: number; phone?: string; maps_url?: string | null; note?: string | null }[];
  crisis?: { helplines?: { name: string; number: string; available?: string }[] } | null;
};

export function fromApi(raw: ApiReply): ChatReply {
  return {
    ...raw,
    // Chips show their label; the backend accepts the label back as the message.
    quick_replies: raw.quick_replies?.map((reply) => reply.label),
    actions: Object.fromEntries(raw.quick_replies?.map((reply) => [reply.label, reply.value]) ?? []),
    schemes: raw.schemes?.map((result) => ({
      name: result.scheme.name,
      benefit: result.scheme.benefit,
      eligibility: result.status === "eligible" ? "Eligible" : "May be eligible",
      reason: result.reason,
      deadline: result.scheme.deadline ?? undefined,
    })),
    places: raw.places?.map((place) => ({
      name: place.name,
      distance: place.distance_km != null ? `${place.distance_km} km away` : undefined,
      rent: place.detail, // rent range for hostels, specialty for clinics
      specialty: place.note ?? undefined,
      phone: place.phone,
      maps_url: place.maps_url ?? undefined,
    })),
    crisis: raw.crisis && {
      helplines: raw.crisis.helplines?.map((line) => ({ name: line.name, number: line.number, available_hours: line.available })),
    },
  };
}

export const supportApiUrl = process.env.NEXT_PUBLIC_SUPPORT_API_URL?.trim().replace(/\/+$/, "");

export class SupportApiError extends Error {
  constructor(public readonly status: number, public readonly detail?: string) {
    super(detail ?? `Support API returned ${status}`);
  }
}

export async function supportRequest(path: string, options: RequestInit, timeoutMs = 15_000) {
  const response = await fetch(`${supportApiUrl}${path}`, {
    ...options,
    signal: AbortSignal.timeout(timeoutMs),
  });

  if (!response.ok && !(options.method === "DELETE" && response.status === 404)) {
    const body = response.status === 422 ? await response.json().catch(() => null) : null;
    throw new SupportApiError(response.status, typeof body?.detail === "string" ? body.detail : undefined);
  }

  return response;
}
