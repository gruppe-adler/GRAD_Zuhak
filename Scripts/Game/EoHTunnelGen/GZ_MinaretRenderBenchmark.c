//! Structured result of a single render benchmark run.
class GZ_MinaretBenchmarkResult
{
	int m_iRunId;
	string m_sState = "idle"; // idle, running, done, timeout, error
	bool m_bTimedOut;
	string m_sTargetName;
	vector m_vCamPos;
	vector m_vCamAngAway;
	vector m_vCamAngSnap;
	int m_iFirstVisibleMs;
	int m_iFirstVisibleFrames;
	int m_iEngineFrame;
	int m_iSnapFrameMs;
	int m_iFirstVisibleFrameMs;
	float m_fAwayAvgMs;
	int m_iAwayMaxMs;
	int m_iAwayFrames;
	int m_iAwayVisibleCount;
	float m_fPostAvgMs;
	float m_fPostAvgFps;
	int m_iPostMinMs;
	int m_iPostMaxMs;
	int m_iPostVisibleCount;
	int m_iPostFrames;
	string m_sSummary;
	string m_sError;
}

//! Render visibility benchmark for debugging tunnel performance.
//!
//! Detection mechanism:
//! Enfusion's Enforce Script exposes `EntityEvent.VISIBLE` and `IEntity.EOnVisible(IEntity owner, int frameNumber)`.
//! When `EntityEvent.VISIBLE` is enabled on an entity's event mask, the engine invokes `EOnVisible` on the CPU
//! during the frame's visibility/culling pass whenever the entity passes frustum + occlusion/distance culling and
//! is queued for rendering on `frameNumber`.
//!
//! Caveats:
//! - `IEntity.IsRendered()` (`enf::Entity::IsRendered()` in C++ docs) is not exposed as a public script getter on
//!   `IEntity`, so `EOnVisible` is the script-accessible render-submission hook.
//! - `EOnVisible` measures CPU-side render submission (culling pass -> draw queue), not GPU rasterization completion
//!   or async texture/LOD streaming completion. Pairing it with wall-clock `System.GetTickCount()` and per-frame
//!   frame-time sampling captures both visibility latency and the actual frame-time cost of the snap.
//!
//! Usage (Play Mode):
//! - Interactive: `Win + Alt` -> `Tunnels benchmark` -> `Run Big_Minaret_02_1 benchmark`
//! - Automated / Agents: `GZ_WB_RenderBenchmark` NetApiHandler or `Docs/minaret_benchmark.py`
//! - Logs: `$profile:GZ_MinaretBenchmark.log` and `$profile:GZ_MinaretBenchmark.jsonl`
class GZ_MinaretRenderBenchmark
{
	static const vector DEFAULT_CAM_POS = "1919.24 -31.35 1130.2";
	static const vector DEFAULT_CAM_ANG_AWAY = "0.3 -88.91 0";
	static const vector DEFAULT_CAM_ANG_SNAP = "0.3 90 0";

	static const string DEFAULT_TARGET_NAME = "Big_Minaret_02_1";
	static const string DEFAULT_TARGET_PREFAB_SUBSTR = "Big_Minaret_02";
	static const vector DEFAULT_TARGET_FALLBACK_POS = "1887.543 -41.787 1129.89";
	static const float TARGET_SEARCH_RADIUS = 15.0;

	static const int DEFAULT_WARMUP_MS = 1000;
	static const int DEFAULT_POST_FRAMES = 30;
	static const int DEFAULT_TIMEOUT_MS = 5000;
	protected static const string LOG_FILE = "$profile:GZ_MinaretBenchmark.log";
	protected static const string JSONL_FILE = "$profile:GZ_MinaretBenchmark.jsonl";

	protected static const int STATE_IDLE = 0;
	protected static const int STATE_WARMUP_AWAY = 1;
	protected static const int STATE_WAIT_VISIBLE = 2;
	protected static const int STATE_SAMPLE_VISIBLE = 3;

	protected static ref GZ_MinaretRenderBenchmark s_Instance;
	protected static ref GZ_MinaretBenchmarkResult s_LastResult;
	protected static int s_iNextRunId = 1;
	protected static IEntity s_Target;
	protected static bool s_bDiagRegistered;
	protected static bool s_bPollRegistered;

	protected int m_iRunId;
	protected vector m_vCamPos = DEFAULT_CAM_POS;
	protected vector m_vCamAngAway = DEFAULT_CAM_ANG_AWAY;
	protected vector m_vCamAngSnap = DEFAULT_CAM_ANG_SNAP;
	protected string m_sTargetName = DEFAULT_TARGET_NAME;
	protected string m_sTargetPrefabSubstr = DEFAULT_TARGET_PREFAB_SUBSTR;
	protected vector m_vTargetFallbackPos = DEFAULT_TARGET_FALLBACK_POS;
	protected int m_iWarmupMs = DEFAULT_WARMUP_MS;
	protected int m_iPostTargetFrames = DEFAULT_POST_FRAMES;
	protected int m_iTimeoutMs = DEFAULT_TIMEOUT_MS;

	protected int m_iState = STATE_IDLE;
	protected CameraBase m_BenchCam;
	protected CameraBase m_PrevCam;
	protected int m_iPrevEventMask;
	protected bool m_bAddedVisibleMask;

	protected int m_iPhaseStartTick;
	protected int m_iLastFrameTick;
	protected int m_iFrameCounter;

	// Away baseline metrics
	protected int m_iAwayFrames;
	protected int m_iAwayTotalMs;
	protected int m_iAwayMaxMs;
	protected int m_iAwayVisibleCount;

	// Snap & first-visible metrics
	protected int m_iSnapTick;
	protected int m_iSnapFrame;
	protected bool m_bSeenVisible;
	protected int m_iFirstVisibleTick;
	protected int m_iFirstVisibleFrame;
	protected int m_iFirstEngineFrame;
	protected int m_iSnapFrameMs;
	protected int m_iFirstVisibleFrameMs;

	// Post-snap window metrics
	protected int m_iPostFrames;
	protected int m_iPostTotalMs;
	protected int m_iPostMinMs;
	protected int m_iPostMaxMs;
	protected int m_iPostVisibleCount;

	//------------------------------------------------------------------------------------------------
	static void Init()
	{
		if (!GZ_Play.In(null))
			return;

		RegisterDiag();

		ArmaReforgerScripted game = GetGame();
		if (game && !s_bPollRegistered)
		{
			s_bPollRegistered = true;
			game.GetCallqueue().CallLater(PollDiag, 200, true);
		}
	}

	//------------------------------------------------------------------------------------------------
	static void Cleanup(bool worldGone = false)
	{
		ArmaReforgerScripted game = GetGame();
		if (game && game.GetCallqueue())
		{
			game.GetCallqueue().Remove(PollDiag);
			if (s_Instance)
				game.GetCallqueue().Remove(s_Instance.Tick);
		}

		s_bPollRegistered = false;

		if (s_Instance)
		{
			if (!worldGone)
				s_Instance.Finish(false);
			else
				s_Instance.m_iState = STATE_IDLE;
			s_Instance = null;
		}

		s_Target = null;
	}

	//------------------------------------------------------------------------------------------------
	static bool IsRunning()
	{
		return s_Instance && s_Instance.m_iState != STATE_IDLE;
	}

	//------------------------------------------------------------------------------------------------
	static string GetStateString()
	{
		if (IsRunning())
			return "running";

		if (s_LastResult)
			return s_LastResult.m_sState;

		return "idle";
	}

	//------------------------------------------------------------------------------------------------
	static GZ_MinaretBenchmarkResult GetLastResult()
	{
		return s_LastResult;
	}

	//------------------------------------------------------------------------------------------------
	static bool Start()
	{
		return StartCustom(
			DEFAULT_TARGET_NAME,
			DEFAULT_TARGET_PREFAB_SUBSTR,
			DEFAULT_TARGET_FALLBACK_POS,
			DEFAULT_CAM_POS,
			DEFAULT_CAM_ANG_AWAY,
			DEFAULT_CAM_ANG_SNAP,
			DEFAULT_WARMUP_MS,
			DEFAULT_POST_FRAMES,
			DEFAULT_TIMEOUT_MS
		);
	}

	//------------------------------------------------------------------------------------------------
	static bool StartCustom(
		string targetName,
		string targetPrefabSubstr,
		vector targetFallbackPos,
		vector camPos,
		vector camAngAway,
		vector camAngSnap,
		int warmupMs,
		int postFrames,
		int timeoutMs)
	{
		if (!GZ_Play.In(null))
		{
			RecordError("Must be run in Play Mode.");
			return false;
		}

		if (!s_Instance)
			s_Instance = new GZ_MinaretRenderBenchmark();

		if (s_Instance.m_iState != STATE_IDLE)
		{
			Print("GZ_MinaretRenderBenchmark: already running.");
			return false;
		}

		s_Instance.m_iRunId = s_iNextRunId++;
		s_Instance.m_sTargetName = targetName;
		s_Instance.m_sTargetPrefabSubstr = targetPrefabSubstr;
		s_Instance.m_vTargetFallbackPos = targetFallbackPos;
		s_Instance.m_vCamPos = camPos;
		s_Instance.m_vCamAngAway = camAngAway;
		s_Instance.m_vCamAngSnap = camAngSnap;
		s_Instance.m_iWarmupMs = Math.Max(0, warmupMs);
		s_Instance.m_iPostTargetFrames = Math.Max(1, postFrames);
		s_Instance.m_iTimeoutMs = Math.Max(500, timeoutMs);

		return s_Instance.Begin();
	}

	//------------------------------------------------------------------------------------------------
	static void OnEntityVisible(IEntity entity, int frameNumber)
	{
		if (!s_Instance || entity != s_Target)
			return;

		s_Instance.HandleTargetVisible(frameNumber);
	}

	//------------------------------------------------------------------------------------------------
	protected static void RecordError(string msg)
	{
		Print("GZ_MinaretRenderBenchmark ERROR: " + msg);
		GZ_MinaretBenchmarkResult res = new GZ_MinaretBenchmarkResult();
		res.m_iRunId = s_iNextRunId - 1;
		res.m_sState = "error";
		res.m_sError = msg;
		res.m_sSummary = msg;
		s_LastResult = res;
	}

	//------------------------------------------------------------------------------------------------
	protected static void RegisterDiag()
	{
		#ifdef ENABLE_DIAG
		if (s_bDiagRegistered)
			return;

		s_bDiagRegistered = true;
		DiagMenu.RegisterMenu(SCR_DebugMenuID.GZ_BENCH_MENU, "Tunnels benchmark", "");
		DiagMenu.RegisterBool(SCR_DebugMenuID.GZ_BENCH_MINARET_RUN, "", "Run Big_Minaret_02_1 benchmark", "Tunnels benchmark");
		DiagMenu.SetValue(SCR_DebugMenuID.GZ_BENCH_MINARET_RUN, 0);
		#endif
	}

	//------------------------------------------------------------------------------------------------
	protected static void PollDiag()
	{
		if (GZ_Play.Gone() || !GZ_Play.In(null))
			return;

		#ifdef ENABLE_DIAG
		if (DiagMenu.GetBool(SCR_DebugMenuID.GZ_BENCH_MINARET_RUN))
		{
			DiagMenu.SetValue(SCR_DebugMenuID.GZ_BENCH_MINARET_RUN, 0);
			Start();
		}
		#endif
	}

	//------------------------------------------------------------------------------------------------
	protected static IEntity FindTargetEntity(BaseWorld world, string targetName, string prefabSubstr, vector fallbackPos)
	{
		if (!world)
			return null;

		if (targetName != "")
		{
			IEntity named = world.FindEntityByName(targetName);
			if (named)
				return named;
		}

		// Unnamed entities in .layer files are displayed as "<Prefab>_1" in World Editor but have no runtime name.
		ref array<IEntity> found = {};
		GZ_MinaretQueryCallback cb = new GZ_MinaretQueryCallback(found, prefabSubstr);
		world.QueryEntitiesBySphere(fallbackPos, TARGET_SEARCH_RADIUS, cb.OnEntity, null, EQueryEntitiesFlags.ALL);

		IEntity best;
		float bestDistSq = 1e12;
		foreach (IEntity ent : found)
		{
			float dSq = vector.DistanceSq(ent.GetOrigin(), fallbackPos);
			if (dSq < bestDistSq)
			{
				bestDistSq = dSq;
				best = ent;
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Begin()
	{
		ArmaReforgerScripted game = GetGame();
		if (!game)
		{
			RecordError("Game instance unavailable.");
			return false;
		}

		BaseWorld world = game.GetWorld();
		CameraManager camMgr = game.GetCameraManager();
		if (!world || !camMgr)
		{
			RecordError("World or CameraManager unavailable.");
			return false;
		}

		s_Target = FindTargetEntity(world, m_sTargetName, m_sTargetPrefabSubstr, m_vTargetFallbackPos);
		if (!s_Target)
		{
			RecordError(string.Format("Could not find %1 (or %2 near %3).", m_sTargetName, m_sTargetPrefabSubstr, m_vTargetFallbackPos));
			return false;
		}

		m_iPrevEventMask = s_Target.GetEventMask();
		m_bAddedVisibleMask = (m_iPrevEventMask & EntityEvent.VISIBLE) == 0;
		if (m_bAddedVisibleMask)
			s_Target.SetEventMask(EntityEvent.VISIBLE);

		EntitySpawnParams spawnParams = new EntitySpawnParams();
		spawnParams.TransformMode = ETransformMode.WORLD;
		Math3D.MatrixIdentity4(spawnParams.Transform);
		spawnParams.Transform[3] = m_vCamPos;

		m_BenchCam = CameraBase.Cast(game.SpawnEntity(CameraBase, world, spawnParams));
		if (!m_BenchCam)
		{
			RestoreTargetMask();
			RecordError("Failed to spawn temporary CameraBase.");
			return false;
		}

		m_BenchCam.SetOrigin(m_vCamPos);
		m_BenchCam.SetAngles(m_vCamAngAway);

		m_PrevCam = camMgr.CurrentCamera();
		camMgr.SetCamera(m_BenchCam);

		ResetMetrics();
		m_iState = STATE_WARMUP_AWAY;
		m_iPhaseStartTick = System.GetTickCount();
		m_iLastFrameTick = m_iPhaseStartTick;

		GZ_MinaretBenchmarkResult running = new GZ_MinaretBenchmarkResult();
		running.m_iRunId = m_iRunId;
		running.m_sState = "running";
		running.m_sTargetName = m_sTargetName;
		running.m_vCamPos = m_vCamPos;
		running.m_vCamAngAway = m_vCamAngAway;
		running.m_vCamAngSnap = m_vCamAngSnap;
		s_LastResult = running;

		game.GetCallqueue().CallLater(Tick, 0, true);
		Print(string.Format("GZ_MinaretRenderBenchmark[#%1]: started. Warming up at %2 ang %3 for %4 ms...", m_iRunId, m_vCamPos, m_vCamAngAway, m_iWarmupMs));
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected void ResetMetrics()
	{
		m_iFrameCounter = 0;
		m_iAwayFrames = 0;
		m_iAwayTotalMs = 0;
		m_iAwayMaxMs = 0;
		m_iAwayVisibleCount = 0;

		m_iSnapTick = 0;
		m_iSnapFrame = 0;
		m_bSeenVisible = false;
		m_iFirstVisibleTick = 0;
		m_iFirstVisibleFrame = 0;
		m_iFirstEngineFrame = 0;
		m_iSnapFrameMs = 0;
		m_iFirstVisibleFrameMs = 0;

		m_iPostFrames = 0;
		m_iPostTotalMs = 0;
		m_iPostMinMs = 999999;
		m_iPostMaxMs = 0;
		m_iPostVisibleCount = 0;
	}

	//------------------------------------------------------------------------------------------------
	protected void HandleTargetVisible(int frameNumber)
	{
		if (m_iState == STATE_WARMUP_AWAY)
		{
			m_iAwayVisibleCount++;
			return;
		}

		if (m_iState == STATE_WAIT_VISIBLE && !m_bSeenVisible)
		{
			m_bSeenVisible = true;
			m_iFirstVisibleTick = System.GetTickCount();
			m_iFirstVisibleFrame = m_iFrameCounter;
			m_iFirstEngineFrame = frameNumber;
		}

		if (m_iState == STATE_WAIT_VISIBLE || m_iState == STATE_SAMPLE_VISIBLE)
			m_iPostVisibleCount++;
	}

	//------------------------------------------------------------------------------------------------
	protected void Tick()
	{
		if (GZ_Play.Gone() || !GZ_Play.In(null))
		{
			Finish(false);
			return;
		}

		int now = System.GetTickCount();
		int dtMs = now - m_iLastFrameTick;
		m_iLastFrameTick = now;
		m_iFrameCounter++;

		if (m_iState == STATE_WARMUP_AWAY)
		{
			m_iAwayFrames++;
			m_iAwayTotalMs += dtMs;
			if (dtMs > m_iAwayMaxMs)
				m_iAwayMaxMs = dtMs;

			if (now - m_iPhaseStartTick >= m_iWarmupMs)
			{
				m_bSeenVisible = false;
				m_iSnapTick = System.GetTickCount();
				m_iSnapFrame = m_iFrameCounter;
				m_BenchCam.SetOrigin(m_vCamPos);
				m_BenchCam.SetAngles(m_vCamAngSnap);
				m_iState = STATE_WAIT_VISIBLE;
			}
			return;
		}

		if (m_iState == STATE_WAIT_VISIBLE)
		{
			if (m_iFrameCounter == m_iSnapFrame + 1)
				m_iSnapFrameMs = dtMs;

			RecordPostSample(dtMs);

			if (m_bSeenVisible)
			{
				m_iFirstVisibleFrameMs = dtMs;
				m_iState = STATE_SAMPLE_VISIBLE;
				return;
			}

			if (now - m_iSnapTick >= m_iTimeoutMs)
			{
				ReportResult(true);
				Finish(true);
			}
			return;
		}

		if (m_iState == STATE_SAMPLE_VISIBLE)
		{
			RecordPostSample(dtMs);
			if (m_iPostFrames >= m_iPostTargetFrames)
			{
				ReportResult(false);
				Finish(true);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void RecordPostSample(int dtMs)
	{
		m_iPostFrames++;
		m_iPostTotalMs += dtMs;
		if (dtMs < m_iPostMinMs)
			m_iPostMinMs = dtMs;
		if (dtMs > m_iPostMaxMs)
			m_iPostMaxMs = dtMs;
	}

	//------------------------------------------------------------------------------------------------
	protected void ReportResult(bool timedOut)
	{
		float awayAvgMs = 0;
		if (m_iAwayFrames > 0)
			awayAvgMs = m_iAwayTotalMs / (float)m_iAwayFrames;

		float postAvgMs = 0;
		float postAvgFps = 0;
		if (m_iPostFrames > 0)
		{
			postAvgMs = m_iPostTotalMs / (float)m_iPostFrames;
			if (postAvgMs > 0.001)
				postAvgFps = 1000.0 / postAvgMs;
		}

		int visLatencyMs = -1;
		int visLatencyFrames = -1;
		if (!timedOut)
		{
			visLatencyMs = m_iFirstVisibleTick - m_iSnapTick;
			visLatencyFrames = m_iFirstVisibleFrame - m_iSnapFrame;
		}

		string summary;
		if (timedOut)
		{
			summary = string.Format(
				"GZ_MinaretRenderBenchmark[#%1] TIMEOUT (%2 ms): %3 did NOT fire EOnVisible after snap to %4 | awayAvg=%5 ms (%6 frames, awayVis=%7) | postAvg=%8 ms (max=%9 ms)",
				m_iRunId, m_iTimeoutMs, m_sTargetName, m_vCamAngSnap, awayAvgMs.ToString(-1, 2), m_iAwayFrames, m_iAwayVisibleCount, postAvgMs.ToString(-1, 2), m_iPostMaxMs);
		}
		else
		{
			// Enforce string.Format takes at most 9 arguments (%10+ is not supported), so split in two
			summary = string.Format(
				"GZ_MinaretRenderBenchmark[#%1] RESULT: firstVisible=%2 ms (%3 frames, engineFrame=%4) | snapFrame=%5 ms | firstVisFrame=%6 ms | awayAvg=%7 ms (max=%8 ms, awayVis=%9)",
				m_iRunId, visLatencyMs, visLatencyFrames, m_iFirstEngineFrame, m_iSnapFrameMs, m_iFirstVisibleFrameMs,
				awayAvgMs.ToString(-1, 2), m_iAwayMaxMs, m_iAwayVisibleCount)
				+ string.Format(
				" | postAvg=%1 ms (%2 FPS, min=%3 ms, max=%4 ms, visFrames=%5/%6)",
				postAvgMs.ToString(-1, 2), postAvgFps.ToString(-1, 1), m_iPostMinMs, m_iPostMaxMs,
				m_iPostVisibleCount, m_iPostFrames);
		}

		GZ_MinaretBenchmarkResult res = new GZ_MinaretBenchmarkResult();
		res.m_iRunId = m_iRunId;
		if (timedOut)
			res.m_sState = "timeout";
		else
			res.m_sState = "done";
		res.m_bTimedOut = timedOut;
		res.m_sTargetName = m_sTargetName;
		res.m_vCamPos = m_vCamPos;
		res.m_vCamAngAway = m_vCamAngAway;
		res.m_vCamAngSnap = m_vCamAngSnap;
		res.m_iFirstVisibleMs = visLatencyMs;
		res.m_iFirstVisibleFrames = visLatencyFrames;
		res.m_iEngineFrame = m_iFirstEngineFrame;
		res.m_iSnapFrameMs = m_iSnapFrameMs;
		res.m_iFirstVisibleFrameMs = m_iFirstVisibleFrameMs;
		res.m_fAwayAvgMs = awayAvgMs;
		res.m_iAwayMaxMs = m_iAwayMaxMs;
		res.m_iAwayFrames = m_iAwayFrames;
		res.m_iAwayVisibleCount = m_iAwayVisibleCount;
		res.m_fPostAvgMs = postAvgMs;
		res.m_fPostAvgFps = postAvgFps;
		if (m_iPostFrames > 0)
			res.m_iPostMinMs = m_iPostMinMs;
		else
			res.m_iPostMinMs = 0;
		res.m_iPostMaxMs = m_iPostMaxMs;
		res.m_iPostVisibleCount = m_iPostVisibleCount;
		res.m_iPostFrames = m_iPostFrames;
		res.m_sSummary = summary;
		s_LastResult = res;

		Print(summary);

		FileHandle f = FileIO.OpenFile(LOG_FILE, FileMode.APPEND);
		if (f)
		{
			f.WriteLine(summary);
			f.Close();
		}

		// Enforce string.Format takes at most 9 arguments, so build the JSON line in three chunks
		string jsonLine = string.Format(
			"{\"runId\":%1,\"state\":\"%2\",\"timedOut\":%3,\"target\":\"%4\",\"firstVisibleMs\":%5,\"firstVisibleFrames\":%6,\"engineFrame\":%7,\"snapFrameMs\":%8,\"firstVisibleFrameMs\":%9",
			res.m_iRunId, res.m_sState, BoolStr(res.m_bTimedOut), res.m_sTargetName,
			res.m_iFirstVisibleMs, res.m_iFirstVisibleFrames, res.m_iEngineFrame,
			res.m_iSnapFrameMs, res.m_iFirstVisibleFrameMs)
			+ string.Format(
			",\"awayAvgMs\":%1,\"awayMaxMs\":%2,\"awayFrames\":%3,\"awayVisibleCount\":%4",
			res.m_fAwayAvgMs.ToString(-1, 2), res.m_iAwayMaxMs, res.m_iAwayFrames, res.m_iAwayVisibleCount)
			+ string.Format(
			",\"postAvgMs\":%1,\"postAvgFps\":%2,\"postMinMs\":%3,\"postMaxMs\":%4,\"postVisibleCount\":%5,\"postFrames\":%6}",
			res.m_fPostAvgMs.ToString(-1, 2), res.m_fPostAvgFps.ToString(-1, 1),
			res.m_iPostMinMs, res.m_iPostMaxMs, res.m_iPostVisibleCount, res.m_iPostFrames);

		FileHandle jf = FileIO.OpenFile(JSONL_FILE, FileMode.APPEND);
		if (jf)
		{
			jf.WriteLine(jsonLine);
			jf.Close();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected static string BoolStr(bool v)
	{
		if (v)
			return "true";
		return "false";
	}

	//------------------------------------------------------------------------------------------------
	protected void RestoreTargetMask()
	{
		if (s_Target && m_bAddedVisibleMask)
			s_Target.ClearEventMask(EntityEvent.VISIBLE);

		m_bAddedVisibleMask = false;
	}

	//------------------------------------------------------------------------------------------------
	protected void Finish(bool restoreCamera)
	{
		ArmaReforgerScripted game = GetGame();
		if (game)
			game.GetCallqueue().Remove(Tick);

		if (restoreCamera && game)
		{
			CameraManager camMgr = game.GetCameraManager();
			if (camMgr && m_PrevCam)
				camMgr.SetCamera(m_PrevCam);
		}

		if (m_BenchCam)
		{
			delete m_BenchCam;
			m_BenchCam = null;
		}

		m_PrevCam = null;
		RestoreTargetMask();
		m_iState = STATE_IDLE;
	}
}

//! Helper callback for QueryEntitiesBySphere
class GZ_MinaretQueryCallback
{
	protected ref array<IEntity> m_aOut;
	protected string m_sSubstr;

	void GZ_MinaretQueryCallback(array<IEntity> outArr, string substr)
	{
		m_aOut = outArr;
		m_sSubstr = substr;
	}

	bool OnEntity(IEntity ent)
	{
		if (!ent)
			return true;

		EntityPrefabData prefab = ent.GetPrefabData();
		if (prefab)
		{
			string name = prefab.GetPrefabName();
			if (name.Contains(m_sSubstr))
				m_aOut.Insert(ent);
		}
		else if (SCR_DestructibleBuildingEntity.Cast(ent))
		{
			m_aOut.Insert(ent);
		}

		return true;
	}
}

//! Hook EOnVisible on SCR_DestructibleBuildingEntity so we can observe Big_Minaret_02_1 without editing prefabs/layers
modded class SCR_DestructibleBuildingEntity
{
	override void EOnVisible(IEntity owner, int frameNumber)
	{
		super.EOnVisible(owner, frameNumber);
		GZ_MinaretRenderBenchmark.OnEntityVisible(this, frameNumber);
	}
}

//! Register DiagMenu and lifecycle hooks in Play Mode
modded class ArmaReforgerScripted
{
	override bool OnGameStart()
	{
		bool ok = super.OnGameStart();
		GZ_MinaretRenderBenchmark.Init();
		return ok;
	}

	override protected void OnBeforeWorldCleanup()
	{
		GZ_MinaretRenderBenchmark.Cleanup();
		super.OnBeforeWorldCleanup();
	}

	override void OnGameEnd()
	{
		GZ_MinaretRenderBenchmark.Cleanup();
		super.OnGameEnd();
	}
}

modded enum SCR_DebugMenuID
{
	GZ_BENCH_MENU,
	GZ_BENCH_MINARET_RUN
}
