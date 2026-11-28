export type Participant = {
  id: string;
  name: string;
  owned: boolean;
  is_self: boolean;
  sponsor_name: string | null;
  status: "WAITLISTED" | "CONFIRMED";
  waiting_position: number | null;
};
export type Match = {
  id: string;
  status: string;
  venue: string;
  field: string;
  confirmed_booking: boolean;
  kickoff: string | null;
  duration_minutes: number | null;
  registration_open: boolean;
  participants: Participant[];
  registration: { revision: number; participants: Participant[] };
};
export type Guest = { id: string; name: string };
export type Desired = { revision: number; attending: boolean; guests: Guest[] };
