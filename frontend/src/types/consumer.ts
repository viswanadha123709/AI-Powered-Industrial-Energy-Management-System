export type DeviceStatus = 'online' | 'offline' | 'revoked';
export type PowerStatus = 'on' | 'off' | 'unknown';
export type ApprovalStatus = 'pending' | 'approved' | 'rejected';
export type RiskStatus = 'normal' | 'warning' | 'critical' | string;
export type FaultStatus = 'open' | 'resolved' | 'false_alarm';
export type CommandAction = 'on' | 'off';
export type CommandStatus = 'pending' | 'completed' | 'failed' | 'expired';

export interface Device {
  id: number;
  device_id: string;
  name: string;
  industry?: number | null;
  status: DeviceStatus;
  power_status?: PowerStatus;
  approval_status?: ApprovalStatus;
  is_industry_approved?: boolean;
  approved_at?: string | null;
  supply_enabled?: boolean;
  last_seen_at: string | null;
  created_at: string;
}

export interface CreateDevicePayload {
  device_id: string;
  name: string;
  industry_id?: string;
}

export interface CreateDeviceResponse extends Device {
  api_key: string;
}

export interface DeviceChannel {
  id: number;
  device: number;
  channel_id: string;
  channel_number: number;
  name: string;
  is_active: boolean;
}

export interface CreateChannelPayload {
  device: number;
  channel_id: string;
  channel_number: number;
  name: string;
  is_active: boolean;
}

export interface UpdateChannelPayload {
  device?: number;
  channel_id?: string;
  channel_number?: number;
  name?: string;
  is_active?: boolean;
}

export interface Appliance {
  id: number;
  channel: number;
  name: string;
  appliance_type: string;
  rated_power: number | null;
  is_controllable: boolean;
  power_status: PowerStatus;
  created_at: string;
}

export interface CreateAppliancePayload {
  channel: number;
  name: string;
  appliance_type: string;
  rated_power: number | null;
  is_controllable: boolean;
}

export interface UpdateAppliancePayload {
  channel?: number;
  name?: string;
  appliance_type?: string;
  rated_power?: number | null;
  is_controllable?: boolean;
}

export interface SensorReading {
  id: number;
  channel: number;
  voltage: number | null;
  current: number | null;
  power: number | null;
  energy: number | null;
  temperature: number | null;
  frequency: number | null;
  power_factor: number | null;
  extra_data?: Record<string, unknown>;
  timestamp: string;
  received_at: string;
}

export interface ChannelLiveState {
  id: number;
  channel: number;
  voltage: number | null;
  current: number | null;
  power: number | null;
  energy: number | null;
  temperature: number | null;
  frequency: number | null;
  power_factor: number | null;
  risk_status: RiskStatus;
  meter_generation?: string;
  last_sequence_number?: number | null;
  last_reading_at?: string | null;
  updated_at: string;
}

export interface DeviceLiveState {
  id: number;
  device: number;
  voltage: number | null;
  current: number | null;
  power: number | null;
  energy: number | null;
  power_factor: number | null;
  meter_generation: string;
  last_sequence_number: number | null;
  last_reading_at: string | null;
  updated_at: string;
}

export interface ApplianceThreshold {
  id: number;
  appliance: number;
  min_voltage: number | null;
  max_voltage: number | null;
  max_current: number | null;
  max_power: number | null;
  max_temperature: number | null;
  emergency_multiplier: number;
}

export interface UpsertThresholdPayload {
  appliance: number;
  min_voltage: number | null;
  max_voltage: number | null;
  max_current: number | null;
  max_power: number | null;
  max_temperature: number | null;
  emergency_multiplier: number;
}

export interface FaultEvent {
  id: number;
  channel: number | null;
  fault_type: string;
  description: string;
  measured_value: number | null;
  threshold_value: number | null;
  status: FaultStatus;
  detected_at: string;
}

export interface AlertItem {
  id: number;
  customer: number;
  fault: number;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface DeviceCommand {
  command_id: string;
  channel: number;
  command: CommandAction;
  status: CommandStatus;
  response_message: string;
  created_at: string;
  completed_at: string | null;
}

export interface CreateCommandPayload {
  channel: number;
  command: CommandAction;
}

export interface DailyEnergySummary {
  id: number;
  customer: number;
  date: string;
  total_energy: number;
  updated_at: string;
}

export interface MonthlyEnergySummary {
  id: number;
  customer: number;
  month: number;
  year: number;
  total_energy: number;
  updated_at: string;
}
