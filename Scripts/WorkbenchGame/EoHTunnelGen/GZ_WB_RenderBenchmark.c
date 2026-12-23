/**
 * GZ_WB_RenderBenchmark.c - Workbench NET API handler for automated render benchmarking.
 *
 * Called via NET API TCP protocol (port 5775): APIFunc = "GZ_WB_RenderBenchmark"
 * Actions:
 *   - "start": starts the render benchmark in Play Mode (optional overrides for target/camera/timings).
 *   - "status": returns current play-mode & benchmark state plus all structured metrics from the latest run.
 */

class GZ_WB_RenderBenchmarkRequest : JsonApiStruct
{
	string action;
	string targetName;
	string targetPrefab;
	string targetPos;
	string camPos;
	string camAngAway;
	string camAngSnap;
	int warmupMs;
	int postFrames;
	int timeoutMs;

	void GZ_WB_RenderBenchmarkRequest()
	{
		RegV("action");
		RegV("targetName");
		RegV("targetPrefab");
		RegV("targetPos");
		RegV("camPos");
		RegV("camAngAway");
		RegV("camAngSnap");
		RegV("warmupMs");
		RegV("postFrames");
		RegV("timeoutMs");
	}
}

class GZ_WB_RenderBenchmarkResponse : JsonApiStruct
{
	string status;
	string message;
	bool inPlayMode;
	string benchState;
	int runId;
	bool timedOut;
	string target;
	int firstVisibleMs;
	int firstVisibleFrames;
	int engineFrame;
	int snapFrameMs;
	int firstVisibleFrameMs;
	float awayAvgMs;
	int awayMaxMs;
	int awayFrames;
	int awayVisibleCount;
	float postAvgMs;
	float postAvgFps;
	int postMinMs;
	int postMaxMs;
	int postVisibleCount;
	int postFrames;
	string summary;

	void GZ_WB_RenderBenchmarkResponse()
	{
		RegV("status");
		RegV("message");
		RegV("inPlayMode");
		RegV("benchState");
		RegV("runId");
		RegV("timedOut");
		RegV("target");
		RegV("firstVisibleMs");
		RegV("firstVisibleFrames");
		RegV("engineFrame");
		RegV("snapFrameMs");
		RegV("firstVisibleFrameMs");
		RegV("awayAvgMs");
		RegV("awayMaxMs");
		RegV("awayFrames");
		RegV("awayVisibleCount");
		RegV("postAvgMs");
		RegV("postAvgFps");
		RegV("postMinMs");
		RegV("postMaxMs");
		RegV("postVisibleCount");
		RegV("postFrames");
		RegV("summary");
	}
}

class GZ_WB_RenderBenchmark : NetApiHandler
{
	override JsonApiStruct GetRequest()
	{
		return new GZ_WB_RenderBenchmarkRequest();
	}

	override JsonApiStruct GetResponse(JsonApiStruct request)
	{
		GZ_WB_RenderBenchmarkRequest req = GZ_WB_RenderBenchmarkRequest.Cast(request);
		GZ_WB_RenderBenchmarkResponse resp = new GZ_WB_RenderBenchmarkResponse();

		bool inPlay = GZ_Play.In(null);
		resp.inPlayMode = inPlay;
		resp.benchState = GZ_MinaretRenderBenchmark.GetStateString();

		string action = req.action;
		if (action == "")
			action = "status";

		if (action == "start")
		{
			if (!inPlay)
			{
				resp.status = "not_in_play";
				resp.message = "Workbench is not in Play Mode. Call EMCP_WB_EditorControl action=play first.";
				return resp;
			}

			if (GZ_MinaretRenderBenchmark.IsRunning())
			{
				resp.status = "busy";
				resp.message = "Benchmark is already running.";
				FillResult(resp);
				return resp;
			}

			string targetName = GZ_MinaretRenderBenchmark.DEFAULT_TARGET_NAME;
			if (req.targetName != "")
				targetName = req.targetName;

			string targetPrefab = GZ_MinaretRenderBenchmark.DEFAULT_TARGET_PREFAB_SUBSTR;
			if (req.targetPrefab != "")
				targetPrefab = req.targetPrefab;

			vector targetPos = GZ_MinaretRenderBenchmark.DEFAULT_TARGET_FALLBACK_POS;
			if (req.targetPos != "")
				targetPos = req.targetPos.ToVector();

			vector camPos = GZ_MinaretRenderBenchmark.DEFAULT_CAM_POS;
			if (req.camPos != "")
				camPos = req.camPos.ToVector();

			vector camAngAway = GZ_MinaretRenderBenchmark.DEFAULT_CAM_ANG_AWAY;
			if (req.camAngAway != "")
				camAngAway = req.camAngAway.ToVector();

			vector camAngSnap = GZ_MinaretRenderBenchmark.DEFAULT_CAM_ANG_SNAP;
			if (req.camAngSnap != "")
				camAngSnap = req.camAngSnap.ToVector();

			int warmupMs = GZ_MinaretRenderBenchmark.DEFAULT_WARMUP_MS;
			if (req.warmupMs > 0)
				warmupMs = req.warmupMs;

			int postFrames = GZ_MinaretRenderBenchmark.DEFAULT_POST_FRAMES;
			if (req.postFrames > 0)
				postFrames = req.postFrames;

			int timeoutMs = GZ_MinaretRenderBenchmark.DEFAULT_TIMEOUT_MS;
			if (req.timeoutMs > 0)
				timeoutMs = req.timeoutMs;

			bool started = GZ_MinaretRenderBenchmark.StartCustom(
				targetName, targetPrefab, targetPos,
				camPos, camAngAway, camAngSnap,
				warmupMs, postFrames, timeoutMs
			);

			FillResult(resp);
			resp.benchState = GZ_MinaretRenderBenchmark.GetStateString();
			if (started)
			{
				resp.status = "started";
				resp.message = "Benchmark started.";
			}
			else
			{
				resp.status = "error";
				resp.message = "Failed to start benchmark (see summary/script.log).";
			}
			return resp;
		}
		else if (action == "status")
		{
			resp.status = "ok";
			FillResult(resp);
			resp.benchState = GZ_MinaretRenderBenchmark.GetStateString();
			resp.message = resp.benchState;
			return resp;
		}

		resp.status = "error";
		resp.message = "Unknown action: " + action + ". Valid: start, status";
		return resp;
	}

	protected void FillResult(GZ_WB_RenderBenchmarkResponse resp)
	{
		GZ_MinaretBenchmarkResult res = GZ_MinaretRenderBenchmark.GetLastResult();
		if (!res)
			return;

		resp.runId = res.m_iRunId;
		resp.timedOut = res.m_bTimedOut;
		resp.target = res.m_sTargetName;
		resp.firstVisibleMs = res.m_iFirstVisibleMs;
		resp.firstVisibleFrames = res.m_iFirstVisibleFrames;
		resp.engineFrame = res.m_iEngineFrame;
		resp.snapFrameMs = res.m_iSnapFrameMs;
		resp.firstVisibleFrameMs = res.m_iFirstVisibleFrameMs;
		resp.awayAvgMs = res.m_fAwayAvgMs;
		resp.awayMaxMs = res.m_iAwayMaxMs;
		resp.awayFrames = res.m_iAwayFrames;
		resp.awayVisibleCount = res.m_iAwayVisibleCount;
		resp.postAvgMs = res.m_fPostAvgMs;
		resp.postAvgFps = res.m_fPostAvgFps;
		resp.postMinMs = res.m_iPostMinMs;
		resp.postMaxMs = res.m_iPostMaxMs;
		resp.postVisibleCount = res.m_iPostVisibleCount;
		resp.postFrames = res.m_iPostFrames;
		resp.summary = res.m_sSummary;
	}
}
