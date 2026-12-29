from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db import DatabaseError
from django.urls import reverse
from django.utils import timezone
from langchain_core.messages import AIMessage, ToolMessage
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import Customer, Industry
from apps.ai_agents.consumer_agent.tools import create_consumer_tools
from apps.ai_agents.models import ChatConversation, ChatMessage
from apps.ai_agents.producer_agent.tools import create_industry_tools
from apps.consumer_panel.models import (
    Alert,
    Appliance,
    ChannelLiveState,
    DailyEnergySummary,
    Device,
    DeviceChannel,
    DeviceCommand,
    DeviceLiveState,
    FaultEvent,
    MonthlyEnergySummary,
)

User = get_user_model()


class FakeBoundLLM:
    """Deterministic fake LLM for testing the Consumer Agent tool-calling loop."""

    def __init__(self, tool_name=None, tool_args=None, final_text="Done."):
        self.tool_name = tool_name
        self.tool_args = tool_args or {}
        self.final_text = final_text
        self.calls = 0
        self.received_messages = []

    def invoke(self, messages):
        self.received_messages = messages
        self.calls += 1
        if self.tool_name and self.calls == 1:
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": self.tool_name,
                        "args": self.tool_args,
                        "id": "call_test_1",
                        "type": "tool_call",
                    }
                ],
            )
        return AIMessage(content=self.final_text)


class FakeChatGroq:
    def __init__(self, bound_llm):
        self.bound_llm = bound_llm

    def bind_tools(self, tools):
        return self.bound_llm

    def invoke(self, messages):
        return AIMessage(content=self.bound_llm.final_text)


class MultiAgentAITests(APITestCase):
    def setUp(self):
        self.cust_user_a = User.objects.create_user(
            username="cust_a@example.com",
            email="cust_a@example.com",
            password="StrongPassword@123",
            first_name="Ravi",
        )
        self.customer_a = Customer.objects.create(user=self.cust_user_a, age=25)

        self.cust_user_b = User.objects.create_user(
            username="cust_b@example.com",
            email="cust_b@example.com",
            password="StrongPassword@123",
            first_name="Sita",
        )
        self.customer_b = Customer.objects.create(user=self.cust_user_b, age=29)

        self.ind_user = User.objects.create_user(
            username="ind@example.com",
            email="ind@example.com",
            password="StrongPassword@123",
            first_name="ABC Industries",
        )
        self.industry = Industry.objects.create(user=self.ind_user, industry_id="IND001")

        self.plain_user = User.objects.create_user(
            username="plain@example.com",
            email="plain@example.com",
            password="StrongPassword@123",
            first_name="NoRole",
        )

        self.device_key = "dev-secret-key-123"
        self.device_a = Device.objects.create(
            customer=self.customer_a,
            industry=self.industry,
            device_id="ESP32_AI_01",
            name="Home Node",
            api_key_hash=make_password(self.device_key),
            status=Device.Status.ONLINE,
            approval_status=Device.ApprovalStatus.APPROVED,
            is_industry_approved=True,
            approved_by=self.industry,
            supply_enabled=True,
        )
        self.channel_a = DeviceChannel.objects.create(
            device=self.device_a,
            channel_id="CH1",
            channel_number=1,
            name="Fan Channel",
            is_active=True,
        )
        self.appliance_a = Appliance.objects.create(
            customer=self.customer_a,
            channel=self.channel_a,
            name="Cooling Fan",
            appliance_type="Fan",
            rated_power=75.0,
            is_controllable=True,
            power_status=Appliance.PowerStatus.ON,
        )
        DeviceLiveState.objects.create(
            device=self.device_a,
            voltage=230.0,
            current=4.2,
            power=966.0,
            energy=108.25,
            power_factor=0.99,
        )
        ChannelLiveState.objects.create(
            channel=self.channel_a,
            voltage=230.0,
            current=0.33,
            power=75.9,
            temperature=36.5,
            energy=4.2,
            frequency=50.0,
            power_factor=0.98,
            risk_status="normal",
        )
        today = timezone.localdate()
        DailyEnergySummary.objects.create(
            customer=self.customer_a,
            date=today,
            total_energy=4.2,
        )
        MonthlyEnergySummary.objects.create(
            customer=self.customer_a,
            month=today.month,
            year=today.year,
            total_energy=42.5,
        )
        prev_month = 12 if today.month == 1 else today.month - 1
        prev_year = today.year - 1 if today.month == 1 else today.year
        MonthlyEnergySummary.objects.create(
            customer=self.customer_a,
            month=prev_month,
            year=prev_year,
            total_energy=38.0,
        )
        fault = FaultEvent.objects.create(
            channel=self.channel_a,
            fault_type="over_current",
            description="Current exceeded threshold",
            measured_value=5.2,
            threshold_value=5.0,
            status=FaultEvent.Status.OPEN,
        )
        Alert.objects.create(
            customer=self.customer_a,
            fault=fault,
            message="Cooling Fan over-current warning",
            is_read=False,
        )

    def _auth_client(self, user):
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_all_consumer_tools_and_ownership_isolation(self):
        tools_a = {t.name: t for t in create_consumer_tools(self.customer_a)}
        tools_b = {t.name: t for t in create_consumer_tools(self.customer_b)}

        self.assertIn("Cooling Fan", tools_a["get_appliances"].invoke({}))

        status_text = tools_a["get_appliance_status"].invoke({"appliance_name": "Cooling Fan"})
        self.assertIn("ON", status_text)
        self.assertIn("230.0 V", status_text)
        self.assertIn("75.9 W", status_text)

        live_text = tools_a["get_live_readings"].invoke({"appliance_name": "Cooling Fan"})
        self.assertIn("230.0 V", live_text)
        self.assertIn("75.9 W", live_text)
        self.assertIn("36.5 C", live_text)
        self.assertIn("50.0 Hz", live_text)
        self.assertIn("power_factor=0.98", live_text)

        all_live = tools_a["get_live_readings"].invoke({})
        self.assertIn("108.25 kWh", all_live)
        self.assertIn("4.2 kWh", all_live)

        self.assertIn("4.2 kWh", tools_a["get_daily_usage"].invoke({}))
        self.assertIn("not a single-day total", tools_a["get_daily_usage"].invoke({}))
        monthly_text = tools_a["get_monthly_usage"].invoke({})
        self.assertIn("42.5 kWh", monthly_text)
        self.assertIn("38.0 kWh", monthly_text)
        self.assertIn("over_current", tools_a["get_alerts"].invoke({}))

        # Customer B has no registered devices and cannot see Customer A's data
        self.assertIn("do not have any registered devices", tools_b["get_appliances"].invoke({}))
        self.assertIn("do not have any registered devices", tools_b["get_appliance_status"].invoke({"appliance_name": "Cooling Fan"}))
        self.assertIn("do not have any registered devices", tools_b["get_live_readings"].invoke({}))
        self.assertIn("do not have any registered devices", tools_b["get_daily_usage"].invoke({}))
        self.assertIn("do not have any registered devices", tools_b["get_monthly_usage"].invoke({}))
        self.assertIn("no alerts", tools_b["get_alerts"].invoke({}))
        self.assertIn("do not have any registered devices", tools_b["turn_off_appliance"].invoke({"appliance_name": "Cooling Fan"}))
        self.assertEqual(DeviceCommand.objects.count(), 0)

    def test_error_handling_for_non_controllable_and_db_errors(self):
        ch2 = DeviceChannel.objects.create(
            device=self.device_a,
            channel_id="CH2",
            channel_number=2,
            name="Monitor Channel",
            is_active=True,
        )
        Appliance.objects.create(
            customer=self.customer_a,
            channel=ch2,
            name="Refrigerator",
            appliance_type="Fridge",
            rated_power=180.0,
            is_controllable=False,
            power_status=Appliance.PowerStatus.ON,
        )
        tools_a = {t.name: t for t in create_consumer_tools(self.customer_a)}

        non_ctrl = tools_a["turn_off_appliance"].invoke({"appliance_name": "Refrigerator"})
        self.assertIn("cannot be controlled", non_ctrl.lower())
        self.assertEqual(DeviceCommand.objects.count(), 0)

        with patch(
            "apps.ai_agents.consumer_agent.tools.consumer_tools.DeviceCommand.objects.create",
            side_effect=DatabaseError("connection lost"),
        ):
            db_err_msg = tools_a["turn_off_appliance"].invoke({"appliance_name": "Cooling Fan"})
        self.assertIn("database error", db_err_msg.lower())
        self.assertNotIn("connection lost", db_err_msg)

    def test_appliance_control_and_esp32_acknowledgement_flow(self):
        tools_a = {t.name: t for t in create_consumer_tools(self.customer_a)}

        # Turning off creates a PENDING command without assuming state already changed
        turn_off_msg = tools_a["turn_off_appliance"].invoke({"appliance_name": "Cooling Fan"})
        self.assertIn("pending", turn_off_msg.lower())
        self.assertIn("awaiting esp32 acknowledgement", turn_off_msg.lower())

        self.appliance_a.refresh_from_db()
        self.assertEqual(self.appliance_a.power_status, Appliance.PowerStatus.ON)

        cmd = DeviceCommand.objects.get(channel=self.channel_a)
        self.assertEqual(cmd.command, DeviceCommand.Command.OFF)
        self.assertEqual(cmd.status, DeviceCommand.Status.PENDING)

        # ESP32 acknowledges execution
        self.client.credentials(HTTP_X_DEVICE_KEY=self.device_key)
        ack_resp = self.client.post(
            reverse("acknowledge-device-command"),
            {
                "device_id": "ESP32_AI_01",
                "command_id": str(cmd.command_id),
                "result": "completed",
                "power_status": "off",
            },
            format="json",
        )
        self.assertEqual(ack_resp.status_code, status.HTTP_200_OK)

        # Status tool now reflects confirmed OFF state
        status_after = tools_a["get_appliance_status"].invoke({"appliance_name": "Cooling Fan"})
        self.assertIn("OFF", status_after)

        # Turn ON tool creates a new pending ON command
        turn_on_msg = tools_a["turn_on_appliance"].invoke({"appliance_name": "Cooling Fan"})
        self.assertIn("ON", turn_on_msg)
        self.assertEqual(DeviceCommand.objects.filter(channel=self.channel_a).count(), 2)

    @patch("apps.ai_agents.consumer_agent.agent.get_chat_llm")
    def test_chat_api_history_continuation_and_security(self, mock_get_llm):
        # Unauthenticated request rejected (401)
        self.client.credentials()
        self.assertEqual(
            self.client.post(reverse("ai-chat"), {"message": "Hi"}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # User with no Customer/Industry role rejected (403)
        self._auth_client(self.plain_user)
        self.assertEqual(
            self.client.post(reverse("ai-chat"), {"message": "Hi"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Customer A starts a new conversation (with tool call)
        fake_bound_1 = FakeBoundLLM(
            tool_name="get_appliances",
            tool_args={},
            final_text="You have 1 appliance: Cooling Fan (ON).",
        )
        mock_get_llm.return_value = FakeChatGroq(fake_bound_1)

        self._auth_client(self.cust_user_a)
        chat_resp_1 = self.client.post(
            reverse("ai-chat"),
            {"message": "Show my appliances"},
            format="json",
        )
        self.assertEqual(chat_resp_1.status_code, status.HTTP_200_OK)
        conv_id = chat_resp_1.data["conversation_id"]
        self.assertIn("Cooling Fan", chat_resp_1.data["response"])

        # Customer A continues the existing conversation
        fake_bound_2 = FakeBoundLLM(
            tool_name="turn_off_appliance",
            tool_args={"appliance_name": "Cooling Fan"},
            final_text="An OFF command is pending ESP32 acknowledgement for Cooling Fan.",
        )
        mock_get_llm.return_value = FakeChatGroq(fake_bound_2)

        chat_resp_2 = self.client.post(
            reverse("ai-chat"),
            {"message": "Turn off my Cooling Fan", "conversation_id": conv_id},
            format="json",
        )
        self.assertEqual(chat_resp_2.status_code, status.HTTP_200_OK)
        self.assertEqual(chat_resp_2.data["conversation_id"], conv_id)
        self.assertEqual(DeviceCommand.objects.filter(channel=self.channel_a).count(), 1)
        # Verify prior turn was passed as history to the LLM
        self.assertTrue(
            any(m.content == "Show my appliances" for m in fake_bound_2.received_messages)
        )

        # Customer A retrieves conversations & messages
        convs_resp = self.client.get(reverse("ai-conversations"))
        self.assertEqual(convs_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(convs_resp.data), 1)

        msgs_resp = self.client.get(reverse("ai-conversation-messages", args=[conv_id]))
        self.assertEqual(msgs_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(msgs_resp.data), 2)

        # Customer B cannot access or continue Customer A's chat history
        self._auth_client(self.cust_user_b)
        self.assertEqual(self.client.get(reverse("ai-conversations")).data, [])
        self.assertEqual(
            self.client.get(reverse("ai-conversation-messages", args=[conv_id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post(
                reverse("ai-chat"),
                {"message": "Hello", "conversation_id": conv_id},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    @patch("apps.ai_agents.producer_agent.agent.get_chat_llm")
    @patch("apps.ai_agents.consumer_agent.agent.run_consumer_agent")
    def test_industry_user_cannot_reach_consumer_agent(
        self, mock_consumer_agent, mock_get_industry_llm
    ):
        mock_get_industry_llm.return_value = FakeChatGroq(
            FakeBoundLLM(
                tool_name="get_all_devices",
                tool_args={},
                final_text="Device ESP32_AI_01 belongs to cust_a@example.com.",
            )
        )
        self._auth_client(self.ind_user)
        resp = self.client.post(
            reverse("ai-chat"),
            {"message": "Show all devices"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("ESP32_AI_01", resp.data["response"])
        mock_consumer_agent.assert_not_called()

    def test_consumer_agent_blocks_unapproved_and_disabled_devices(self):
        tools_a = {t.name: t for t in create_consumer_tools(self.customer_a)}

        # Unapproved device blocks consumer appliance command
        self.device_a.is_industry_approved = False
        self.device_a.approval_status = Device.ApprovalStatus.PENDING
        self.device_a.save()

        unapproved_msg = tools_a["turn_off_appliance"].invoke({"appliance_name": "Cooling Fan"})
        self.assertIn("pending industry approval", unapproved_msg.lower())
        self.assertEqual(DeviceCommand.objects.count(), 0)

        # Approved but Industry-disabled device blocks consumer appliance command
        self.device_a.is_industry_approved = True
        self.device_a.approval_status = Device.ApprovalStatus.APPROVED
        self.device_a.supply_enabled = False
        self.device_a.save()

        disabled_msg = tools_a["turn_off_appliance"].invoke({"appliance_name": "Cooling Fan"})
        self.assertIn("disabled by the industry", disabled_msg.lower())
        self.assertEqual(DeviceCommand.objects.count(), 0)

    def test_industry_tools_monitoring_approval_control_and_no_appliance_tools(self):
        ind_tools = {t.name: t for t in create_industry_tools(self.industry)}

        # Industry Agent must never have consumer appliance ON/OFF tools
        self.assertNotIn("turn_on_appliance", ind_tools)
        self.assertNotIn("turn_off_appliance", ind_tools)

        self.assertIn("cust_a@example.com", ind_tools["get_all_consumers"].invoke({}))
        self.assertIn("ESP32_AI_01", ind_tools["get_all_devices"].invoke({}))
        self.assertIn("Cooling Fan", ind_tools["get_device_details"].invoke({"device_id": "ESP32_AI_01"}))
        self.assertIn("230.0 V", ind_tools["get_device_live_readings"].invoke({"device_id": "ESP32_AI_01"}))
        self.assertIn("Cooling Fan", ind_tools["get_device_appliances"].invoke({"device_id": "ESP32_AI_01"}))

        # Consumer cannot invoke industry approval/stop tools
        cust_tools = {t.name: t for t in create_consumer_tools(self.customer_a)}
        self.assertNotIn("approve_device", cust_tools)
        self.assertNotIn("stop_device", cust_tools)

        # Unapproved device appears in get_unapproved_devices and can be approved + stopped
        self.device_a.is_industry_approved = False
        self.device_a.approval_status = Device.ApprovalStatus.PENDING
        self.device_a.save()

        self.assertIn("ESP32_AI_01", ind_tools["get_unapproved_devices"].invoke({}))
        approve_out = ind_tools["approve_device"].invoke({"device_id": "ESP32_AI_01"})
        self.assertIn("approved", approve_out.lower())

        stop_out = ind_tools["stop_device"].invoke({"device_id": "ESP32_AI_01"})
        self.assertIn("pending", stop_out.lower())
        self.assertIn("esp32 acknowledges", stop_out.lower())
        self.device_a.refresh_from_db()
        self.assertTrue(self.device_a.supply_enabled)

    @patch("apps.ai_agents.consumer_agent.agent.get_chat_llm", side_effect=ValueError("GROQ_API_KEY missing"))
    def test_ai_error_does_not_create_orphan_conversation(self, _mock_err):
        self._auth_client(self.cust_user_a)
        resp = self.client.post(
            reverse("ai-chat"),
            {"message": "Show my appliances"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(ChatConversation.objects.count(), 0)
        self.assertEqual(ChatMessage.objects.count(), 0)

    @patch("apps.ai_agents.consumer_agent.agent.get_chat_llm")
    def test_all_eight_consumer_agent_example_prompts_end_to_end(self, mock_get_llm):
        ch_light = DeviceChannel.objects.create(
            device=self.device_a,
            channel_id="CH3",
            channel_number=3,
            name="Light Channel",
            is_active=True,
        )
        light = Appliance.objects.create(
            customer=self.customer_a,
            channel=ch_light,
            name="Living Room Light",
            appliance_type="Light",
            rated_power=12.0,
            is_controllable=True,
            power_status=Appliance.PowerStatus.ON,
        )

        prompt_cases = [
            ("Show me all my appliances.", "get_appliances", {}, ["Cooling Fan", "Living Room Light"]),
            ("Is my fan currently ON or OFF?", "get_appliance_status", {"appliance_name": "fan"}, ["Cooling Fan", "ON"]),
            ("Show me my latest voltage and current readings.", "get_live_readings", {}, ["230.0 V", "0.33 A"]),
            ("How many units have I consumed today?", "get_daily_usage", {}, ["4.2 kWh"]),
            ("Show my electricity consumption this month.", "get_monthly_usage", {}, ["42.5 kWh", "38.0 kWh"]),
            ("Do I have any active alerts?", "get_alerts", {}, ["over_current", "Cooling Fan"]),
            ("Turn ON my fan.", "turn_on_appliance", {"appliance_name": "fan"}, ["pending", "ESP32 acknowledgement"]),
            ("Turn OFF my light.", "turn_off_appliance", {"appliance_name": "light"}, ["pending", "ESP32 acknowledgement"]),
        ]

        self._auth_client(self.cust_user_a)

        for prompt_text, expected_tool, tool_args, expected_tool_snippets in prompt_cases:
            class PromptValidatingLLM:
                def __init__(self, t_name, t_args):
                    self.t_name = t_name
                    self.t_args = t_args
                    self.calls = 0
                    self.last_tool_output = ""

                def bind_tools(self, _tools):
                    return self

                def invoke(self, messages):
                    self.calls += 1
                    if self.calls == 1:
                        return AIMessage(
                            content="",
                            tool_calls=[
                                {
                                    "name": self.t_name,
                                    "args": self.t_args,
                                    "id": f"call_{self.t_name}",
                                    "type": "tool_call",
                                }
                            ],
                        )
                    tool_msgs = [m.content for m in messages if isinstance(m, ToolMessage)]
                    self.last_tool_output = tool_msgs[-1] if tool_msgs else ""
                    return AIMessage(content=f"Tool result: {self.last_tool_output}")

            mock_get_llm.return_value = PromptValidatingLLM(expected_tool, tool_args)
            resp = self.client.post(
                reverse("ai-chat"),
                {"message": prompt_text},
                format="json",
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            for snippet in expected_tool_snippets:
                self.assertIn(snippet, resp.data["response"])

        # Control commands must stay pending and must not prematurely alter confirmed power_status.
        fan_cmd = DeviceCommand.objects.get(channel=self.channel_a)
        light_cmd = DeviceCommand.objects.get(channel=ch_light)
        self.assertEqual(fan_cmd.command, DeviceCommand.Command.ON)
        self.assertEqual(fan_cmd.status, DeviceCommand.Status.PENDING)
        self.assertEqual(light_cmd.command, DeviceCommand.Command.OFF)
        self.assertEqual(light_cmd.status, DeviceCommand.Status.PENDING)

        light.refresh_from_db()
        self.assertEqual(light.power_status, Appliance.PowerStatus.ON)
