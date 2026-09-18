PROGRAM prog0
  VAR
    (* The only real physical output. Deliberately NOT assigned anywhere
       in this program body. Every value it holds comes from an external
       Modbus TCP coil write (coil 0) -- from your control script now,
       from the attack script later. That's not a gap in the logic, it's
       the actual point of the target: nothing in the PLC's own program
       arbitrates who is allowed to set this bit. *)
    SSR_Control AT %QX0.0 : BOOL := FALSE;

    (* Genuine health signal for the Monitoring page: free-running,
       increments every scan, wraps at 30000. If this is moving, the
       runtime is alive and actually scanning. If it's frozen, nothing
       else on this page can be trusted regardless of what Value shows. *)
    Heartbeat AT %QW0 : INT := 0;

    (* FDIA target (docs/detection-design.md Section 5): the real sensors
       live on the IDS laptop's private serial lines, out of reach of a
       network attacker -- so there is nothing for a false-data-injection
       attack to corrupt unless a copy of those readings is exposed on the
       Modbus TCP wire. ids/bridge.py mirrors the real Arduino-hub readings
       into these five registers during normal operation; the IDS's own
       ground-truth read is taken straight from the serial port, before the
       bridge, so a mismatch here against that ground truth is FDIA (Stage
       6e). None of these are assigned anywhere in this program body --
       same deliberate pattern as SSR_Control above: only external Modbus
       writes touch them, from the bridge normally and from an attacker
       during an FDIA attack. Fixed-point INT (no float registers in this
       OpenPLC version): value = register / scale.
       %QW1..%QW5 confirmed to have no physical GPIO/PWM binding on this
       hardware layer -- only %QW0 does (see CLAUDE.md). *)
    Voltage_x10 AT %QW1 : INT := 0;        (* volts * 10 *)
    Current_x100 AT %QW2 : INT := 0;       (* amps * 100 *)
    RPM_raw AT %QW3 : INT := 0;            (* rpm, unscaled *)
    Temp_x10 AT %QW4 : INT := 0;           (* deg C * 10 *)
    ApparentPower_x10 AT %QW5 : INT := 0;  (* watts (V * I, no PF measured) * 10 *)
  END_VAR

  IF Heartbeat >= 30000 THEN
    Heartbeat := 0;
  ELSE
    Heartbeat := Heartbeat + 1;
  END_IF;

END_PROGRAM


CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0(INTERVAL := T#20ms, PRIORITY := 0);
    PROGRAM instance0 WITH task0 : prog0;
  END_RESOURCE
END_CONFIGURATION
