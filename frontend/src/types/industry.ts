import type { CommandAction, CommandStatus, DeviceStatus, PowerStatus } from './consumer';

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
  updated_at: string;
}

export interface IndustryDevice {
  id: number;
  device_id: string;
  name: string;
  customer_name: string;
  customer_email: string;
  status: DeviceStatus;
  power_status: PowerStatus;
  last_seen_at: string | null;
  latest_reading: IndustryDeviceLatestReading | null;
  latest_command: IndustryDeviceCommand | null;
  created_at: string;
}
