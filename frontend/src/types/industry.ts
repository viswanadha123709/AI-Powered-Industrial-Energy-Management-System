import type {
  ApprovalStatus,
  CommandAction,
  CommandStatus,
  DeviceStatus,
  PowerStatus,
  RiskStatus,
} from './consumer';

export type BatteryStatus = 'charging' | 'discharging' | 'idle';

export interface ProducerProfile {
  id: number;
  industry: number;
  name: string;
  created_at: string;
}

export interface BatteryReading {
  id: number;
  battery: number;
  voltage: number;
  current: number;
  power: number;
  battery_percentage: number;
  stored_energy: number;
  status: BatteryStatus;
  created_at: string;
}

export interface Battery {
  id: number;
  producer: number;
  name: string;
  capacity: number;
  is_active: boolean;
  latest_reading: BatteryReading | null;
  created_at: string;
}

export interface IndustryDeviceCommand {
  id: number;
  command_id: string;
  device: number;
  command: CommandAction;
  status: CommandStatus;
  response_message: string;
  created_at: string;
  completed_at: string | null;
}

export interface IndustryDeviceLatestReading {
  channel_id: string;
  voltage: number | null;
  current: number | null;
  power: number | null;
  energy: number | null;
  temperature: number | null;
  frequency: number | null;
  power_factor: number | null;
  risk_status: RiskStatus;
  updated_at: string;
}

export interface IndustryDevice {
  id: number;
  device_id: string;
  name: string;
  customer_id: number;
  customer_name: string;
  customer_email: string;
  status: DeviceStatus;
  power_status: PowerStatus;
  approval_status: ApprovalStatus;
  is_industry_approved: boolean;
  approved_at: string | null;
  supply_enabled: boolean;
  last_seen_at: string | null;
  channel_count: number;
  appliance_count: number;
  latest_reading: IndustryDeviceLatestReading | null;
  latest_command: IndustryDeviceCommand | null;
  created_at: string;
}

export interface IndustryConsumerDeviceBrief {
  id: number;
  device_id: string;
  name: string;
  status: DeviceStatus;
  power_status: PowerStatus;
  approval_status: ApprovalStatus;
  is_industry_approved: boolean;
  supply_enabled: boolean;
  last_seen_at: string | null;
}

export interface IndustryConsumerSummary {
  id: number;
  name: string;
  email: string;
  age: number;
  created_at: string;
  device_count: number;
  online_device_count: number;
  approved_device_count: number;
  today_energy_kwh: number;
  monthly_energy_kwh: number;
  devices: IndustryConsumerDeviceBrief[];
}

export interface IndustryChannelLiveState {
  voltage: number | null;
  current: number | null;
  power: number | null;
  energy: number | null;
  temperature: number | null;
  frequency: number | null;
  power_factor: number | null;
  risk_status: RiskStatus;
  updated_at: string;
}

export interface IndustryChannelApplianceInfo {
  id: number;
  name: string;
  appliance_type: string;
  rated_power: number | null;
  is_controllable: boolean;
  power_status: PowerStatus;
}

export interface IndustryDeviceChannelDetail {
  id: number;
  channel_id: string;
  channel_number: number;
  name: string;
  is_active: boolean;
  live_state: IndustryChannelLiveState | null;
  appliance: IndustryChannelApplianceInfo | null;
}

export interface IndustryDeviceConsumerSideInfo {
  id: number;
  name: string;
  email: string;
  age: number;
  created_at: string;
  today_energy_kwh: number;
  monthly_energy_kwh: number;
}

export interface IndustryDeviceDetail extends IndustryDevice {
  consumer: IndustryDeviceConsumerSideInfo;
  channels: IndustryDeviceChannelDetail[];
  recent_commands: IndustryDeviceCommand[];
  total_live_power: number | null;
}

export interface IndustrySystemOverview {
  total_consumers: number;
  total_devices: number;
  online_devices: number;
  offline_devices: number;
  approved_devices: number;
  unapproved_devices: number;
  pending_approval_devices: number;
  rejected_devices: number;
  supply_enabled_devices: number;
  supply_disabled_devices: number;
}
