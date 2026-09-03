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
