#ifdef WORKBENCH
//! Camera-guided Workbench review tool for replaced assets (e.g. Takistan dependency removal).
//!
//! Workflow:
//!   1. Select "GZ Swap Review" in the World Editor toolbar.
//!   2. (Phase 0, while Takistan is loaded) Click "Dump Takistan Info (Phase 0)" to measure exact
//!      bounds, ancestor chains, MeshObject component GUIDs, and VObject material slot names into
//!      $profile:GZ_Takistan_Phase0_Dump.txt.
//!   3. (Review, after replacements) The tool reads $GRAD_Zuhak:Docs/TakistanReview_Manifest.txt
//!      (fallback $profile:GZ_TakistanReview_Manifest.txt), flies the camera in front of each item,
//!      highlights the target with 3D debug markers + HUD, and provides [Accept (OK)] and
//!      [Incorrect (Flag)] buttons. Every verdict is saved to $profile:GZ_TakistanReview_Log.txt
//!      (resuming across restarts) and echoed to console.log with a [GZ_REVIEW] prefix.

class GZ_ReviewItem
{
	int m_iId;
	string m_sCategory;
	string m_sArea;
	string m_sLayer;
	string m_sOldAsset;
	string m_sNewAsset;
	vector m_vPos;
	float m_fYaw;
	float m_fRadius;
	float m_fDist;
	string m_sSummary;

	string m_sStatus;	// "PENDING", "ACCEPTED", "INCORRECT"
	string m_sNote;
	vector m_vUserCam;
}

[WorkbenchToolAttribute(
	name: "GZ Swap Review",
	description: "Flies the camera in front of every replaced asset with Accept / Incorrect buttons and persistent verdict logging.",
	wbModules: {"WorldEditor"},
	awesomeFontCode: 0xF06E
)]
class GZ_TakistanReviewTool : WorldEditorTool
{
	protected static const string MANIFEST_ADDON = "$GRAD_Zuhak:Docs/TakistanReview_Manifest.txt";
	protected static const string MANIFEST_PROFILE = "$profile:GZ_TakistanReview_Manifest.txt";
	protected static const string LOG_FILE = "$profile:GZ_TakistanReview_Log.txt";
	protected static const string DUMP_FILE = "$profile:GZ_Takistan_Phase0_Dump.txt";
	protected static const string ATC_DUMP_FILE = "$profile:GZ_ATC_Houses_Dump.txt";

	protected static const int COL_PENDING = 0xFFFFFF00;
	protected static const int COL_ACCEPTED = 0xFF30E060;
	protected static const int COL_INCORRECT = 0xFFFF3838;
	protected static const int COL_CAM_ARROW = 0xFF40D0FF;

	[Attribute("", UIWidgets.EditBox, "Optional note saved when clicking Incorrect (cleared automatically after verdict)", category: "Review")]
	protected string m_sNote;

	[Attribute("0", UIWidgets.ComboBox, "Which items Previous / Next step through", "", { ParamEnum("All", "0"), ParamEnum("Unreviewed Only", "1"), ParamEnum("Incorrect Only", "2"), ParamEnum("Accepted Only", "3") }, category: "Review")]
	protected int m_iFilter;

	[Attribute("1", UIWidgets.EditBox, "Item # to jump to (1-based index)", category: "Navigation")]
	protected int m_iJumpIndex;

	[Attribute("1.0", UIWidgets.Slider, "Camera framing distance multiplier", "0.4 3.0 0.1", category: "Camera")]
	protected float m_fDistScale;

	[Attribute("1", UIWidgets.CheckBox, "Automatically fly to the next item after clicking Accept or Incorrect", category: "Camera")]
	protected bool m_bAutoAdvance;

	protected ref array<ref GZ_ReviewItem> m_aItems = {};
	protected int m_iCurrent = -1;
	protected ref SCR_DebugShapeManager m_Shapes = new SCR_DebugShapeManager();
	protected ref DebugTextScreenSpace m_Hud;

	//------------------------------------------------------------------------------------------------
	protected bool EnsureHud()
	{
		if (m_Hud)
			return true;

		if (!m_API)
			return false;

		BaseWorld world = m_API.GetWorld();
		if (!world)
			return false;

		m_Hud = DebugTextScreenSpace.Create(world, "", DebugTextFlags.FACE_CAMERA, 20, 62, 14, 0xFFFFFFFF, 0xE6151A22);
		return m_Hud != null;
	}

	//------------------------------------------------------------------------------------------------
	protected void SetHud(string text)
	{
		if (EnsureHud())
			m_Hud.SetText(text);
	}

	//------------------------------------------------------------------------------------------------
	override void OnActivate()
	{
		m_Shapes.Clear();
		m_Hud = null;
		LoadManifest();
		LoadVerdicts();
		if (!m_aItems.IsEmpty())
		{
			int firstPending = FindNextMatching(-1, 1);
			if (firstPending >= 0)
				GoToIndex(firstPending);
			else
				GoToIndex(0);
		}
		else
		{
			UpdateHud();
		}
	}

	//------------------------------------------------------------------------------------------------
	override void OnDeActivate()
	{
		m_Shapes.Clear();
		m_Hud = null;
	}

	//------------------------------------------------------------------------------------------------
	override void OnBeforeUnloadWorld()
	{
		m_Shapes.Clear();
		m_Hud = null;
	}

	//------------------------------------------------------------------------------------------------
	// Main Review Verdict Buttons
	//------------------------------------------------------------------------------------------------

	[ButtonAttribute("Accept (OK)", true)]
	protected void MarkAccepted()
	{
		RecordVerdict("ACCEPTED");
	}

	[ButtonAttribute("Incorrect (Flag)")]
	protected void MarkIncorrect()
	{
		RecordVerdict("INCORRECT");
	}

	[ButtonAttribute("Previous")]
	protected void GoPrev()
	{
		if (m_aItems.IsEmpty())
		{
			ReloadAll();
			return;
		}

		int idx = FindPrevMatching(m_iCurrent, m_iFilter);
		if (idx >= 0)
			GoToIndex(idx);
		else
			SetHud("GZ Swap Review: no previous item matches current filter.");
	}

	[ButtonAttribute("Next")]
	protected void GoNext()
	{
		if (m_aItems.IsEmpty())
		{
			ReloadAll();
			return;
		}

		int idx = FindNextMatching(m_iCurrent, m_iFilter);
		if (idx >= 0)
			GoToIndex(idx);
		else
			SetHud("GZ Swap Review: no next item matches current filter.");
	}

	[ButtonAttribute("Next Unreviewed")]
	protected void GoNextUnreviewed()
	{
		int idx = FindNextMatching(m_iCurrent, 1);
		if (idx < 0)
			idx = FindNextMatching(-1, 1);
		if (idx >= 0)
			GoToIndex(idx);
		else
			SetHud("GZ Swap Review: all items reviewed! Click 'Print Summary to Log'.");
	}

	[ButtonAttribute("Next Incorrect")]
	protected void GoNextIncorrect()
	{
		int idx = FindNextMatching(m_iCurrent, 2);
		if (idx < 0)
			idx = FindNextMatching(-1, 2);
		if (idx >= 0)
			GoToIndex(idx);
		else
			SetHud("GZ Swap Review: 0 items flagged as INCORRECT.");
	}

	[ButtonAttribute("Jump to #")]
	protected void GoJump()
	{
		if (m_aItems.IsEmpty())
			LoadManifest();
		if (m_aItems.IsEmpty())
			return;

		int idx = m_iJumpIndex - 1;
		if (idx < 0)
			idx = 0;
		if (idx >= m_aItems.Count())
			idx = m_aItems.Count() - 1;
		GoToIndex(idx);
	}

	[ButtonAttribute("Reframe Camera")]
	protected void ReframeCurrent()
	{
		if (m_iCurrent >= 0 && m_iCurrent < m_aItems.Count())
			GoToIndex(m_iCurrent);
	}

	[ButtonAttribute("Select Nearest Entity")]
	protected void SelectNearestTarget()
	{
		if (!m_API || m_iCurrent < 0 || m_iCurrent >= m_aItems.Count())
			return;

		GZ_ReviewItem item = m_aItems[m_iCurrent];
		vector target = ResolveTargetPos(item);
		IEntitySource best = null;
		float bestDistSq = Math.Max(item.m_fRadius * item.m_fRadius, 225.0);
		int count = m_API.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_API.GetEditorEntity(i);
			if (!src)
				continue;

			IEntity ent = m_API.SourceToEntity(src);
			if (!ent)
				continue;

			string ancPath = "";
			BaseContainer anc = src.GetAncestor();
			if (anc)
				ancPath = anc.GetResourceName();

			if (!item.m_sNewAsset.IsEmpty() && !ancPath.Contains(item.m_sNewAsset))
				continue;

			float d2 = vector.DistanceSq(ent.GetOrigin(), target);
			if (d2 < bestDistSq)
			{
				bestDistSq = d2;
				best = src;
			}
		}

		if (best)
		{
			m_API.ClearEntitySelection();
			m_API.SetEntitySelection(best);
			Print(string.Format("[GZ_REVIEW] Selected nearest matching entity for #%1 (%2)", item.m_iId, item.m_sNewAsset));
		}
		else
		{
			Print(string.Format("[GZ_REVIEW] No matching entity found near #%1 (%2) for %3", item.m_iId, target.ToString(), item.m_sNewAsset), LogLevel.WARNING);
		}
	}

	[ButtonAttribute("Reload Manifest & Log")]
	protected void ReloadAll()
	{
		LoadManifest();
		LoadVerdicts();
		if (!m_aItems.IsEmpty())
		{
			if (m_iCurrent < 0 || m_iCurrent >= m_aItems.Count())
				m_iCurrent = 0;
			GoToIndex(m_iCurrent);
		}
		else
		{
			m_iCurrent = -1;
			UpdateHud();
		}
	}

	[ButtonAttribute("Print Summary to Log")]
	protected void PrintSummary()
	{
		int acc = 0;
		int inc = 0;
		int pen = 0;
		foreach (GZ_ReviewItem it : m_aItems)
		{
			if (it.m_sStatus == "ACCEPTED")
				acc++;
			else if (it.m_sStatus == "INCORRECT")
				inc++;
			else
				pen++;
		}

		Print(string.Format("[GZ_REVIEW] SUMMARY: total=%1 | ACCEPTED=%2 | INCORRECT=%3 | PENDING=%4 | log=%5", m_aItems.Count(), acc, inc, pen, LOG_FILE));
		foreach (GZ_ReviewItem bad : m_aItems)
		{
			if (bad.m_sStatus == "INCORRECT")
				Print(string.Format("[GZ_REVIEW] FLAGGED #%1 | %2 | %3 | %4 -> %5 | pos=%6 | cam=%7 | note=%8", bad.m_iId, bad.m_sArea, bad.m_sLayer, bad.m_sOldAsset, bad.m_sNewAsset, bad.m_vPos.ToString(), bad.m_vUserCam.ToString(), bad.m_sNote));
		}

		UpdateHud();
	}

	//------------------------------------------------------------------------------------------------
	// Review Core Logic
	//------------------------------------------------------------------------------------------------

	protected void RecordVerdict(string status)
	{
		if (m_aItems.IsEmpty())
		{
			SetHud("GZ Swap Review: manifest not loaded yet.");
			return;
		}

		if (m_iCurrent < 0 || m_iCurrent >= m_aItems.Count())
		{
			GoToIndex(0);
			return;
		}

		GZ_ReviewItem item = m_aItems[m_iCurrent];
		item.m_sStatus = status;

		string cleanNote = m_sNote;
		cleanNote.Replace("|", "/");
		cleanNote.Replace("\n", " ");
		cleanNote.Replace("\r", " ");
		cleanNote.Trim();
		item.m_sNote = cleanNote;

		vector camPos = item.m_vPos;
		if (m_API && m_API.GetWorld())
		{
			vector camMat[4];
			BaseWorld world = m_API.GetWorld();
			world.GetCamera(world.GetCurrentCameraId(), camMat);
			camPos = camMat[3];
		}
		item.m_vUserCam = camPos;

		string posStr = string.Format("%1 %2 %3", item.m_vPos[0], item.m_vPos[1], item.m_vPos[2]);
		string camStr = string.Format("%1 %2 %3", camPos[0], camPos[1], camPos[2]);
		string row = string.Format("%1|%2|%3|%4|%5|%6", item.m_iId, status, item.m_sArea, item.m_sLayer, item.m_sOldAsset, item.m_sNewAsset)
			+ string.Format("|%1|%2|%3|%4", posStr, camStr, cleanNote, System.GetTickCount());

		FileHandle f = FileIO.OpenFile(LOG_FILE, FileMode.APPEND);
		if (f)
		{
			f.WriteLine(row);
			f.Close();
		}

		Print(string.Format("[GZ_REVIEW] #%1 %2 | %3 | %4 | %5 -> %6 | pos=(%7) | cam=(%8) | note='%9'", item.m_iId, status, item.m_sArea, item.m_sLayer, item.m_sOldAsset, item.m_sNewAsset, posStr, camStr, cleanNote));

		m_sNote = "";
		DrawItemShapes(item);
		UpdateHud();

		if (m_bAutoAdvance)
		{
			int nextIdx = FindNextMatching(m_iCurrent, m_iFilter);
			if (nextIdx < 0 && m_iFilter == 0)
				nextIdx = FindNextMatching(m_iCurrent, 1);
			if (nextIdx >= 0)
				GoToIndex(nextIdx);
			else
				PrintSummary();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected bool MatchesFilter(GZ_ReviewItem it, int filter)
	{
		if (filter == 0)
			return true;
		if (filter == 1)
			return it.m_sStatus == "PENDING";
		if (filter == 2)
			return it.m_sStatus == "INCORRECT";
		if (filter == 3)
			return it.m_sStatus == "ACCEPTED";
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected int FindNextMatching(int fromIdx, int filter)
	{
		for (int i = fromIdx + 1; i < m_aItems.Count(); i++)
		{
			if (MatchesFilter(m_aItems[i], filter))
				return i;
		}
		return -1;
	}

	//------------------------------------------------------------------------------------------------
	protected int FindPrevMatching(int fromIdx, int filter)
	{
		for (int i = fromIdx - 1; i >= 0; i--)
		{
			if (MatchesFilter(m_aItems[i], filter))
				return i;
		}
		return -1;
	}

	//------------------------------------------------------------------------------------------------
	protected vector ResolveTargetPos(GZ_ReviewItem item)
	{
		vector p = item.m_vPos;
		if (m_API)
		{
			float groundY;
			if (m_API.TryGetTerrainSurfaceY(p[0], p[2], groundY))
			{
				// Entities stored with Y=0 (or terrain-relative) snap onto ground surface
				if (Math.AbsFloat(p[1]) < 0.05 || p[1] < groundY - 25.0)
					p[1] = groundY + Math.Min(item.m_fRadius * 0.35, 3.0);
			}
		}
		return p;
	}

	//------------------------------------------------------------------------------------------------
	protected void GoToIndex(int idx)
	{
		if (!m_API || idx < 0 || idx >= m_aItems.Count())
			return;

		m_iCurrent = idx;
		m_iJumpIndex = idx + 1;
		GZ_ReviewItem item = m_aItems[idx];

		vector target = ResolveTargetPos(item);
		float scale = m_fDistScale;
		if (scale < 0.3)
			scale = 1.0;

		float dist = Math.Max(item.m_fDist * scale, 5.0);
		float yawRad = (item.m_fYaw + 35.0) * Math.DEG2RAD;
		vector offset = Vector(Math.Sin(yawRad) * dist, Math.Max(dist * 0.42, 2.8), Math.Cos(yawRad) * dist);
		vector camPos = target + offset;

		float camGround;
		if (m_API.TryGetTerrainSurfaceY(camPos[0], camPos[2], camGround))
		{
			if (camPos[1] < camGround + 2.2)
				camPos[1] = camGround + 2.2;
		}

		vector lookDir = target - camPos;
		if (lookDir.LengthSq() < 0.001)
			lookDir = Vector(0, -0.3, 1);
		lookDir.Normalize();

		m_API.SetCamera(camPos, lookDir);
		DrawItemShapes(item);
		UpdateHud();
	}

	//------------------------------------------------------------------------------------------------
	protected void DrawItemShapes(GZ_ReviewItem item)
	{
		m_Shapes.Clear();
		if (!item)
			return;

		vector target = ResolveTargetPos(item);
		int col = COL_PENDING;
		if (item.m_sStatus == "ACCEPTED")
			col = COL_ACCEPTED;
		else if (item.m_sStatus == "INCORRECT")
			col = COL_INCORRECT;

		float r = Math.Max(item.m_fRadius, 1.5);
		int flags = ShapeFlags.NOZBUFFER | ShapeFlags.WIREFRAME;
		m_Shapes.AddSphere(target, r, col, flags);
		m_Shapes.AddArrow(target + Vector(0, r + 6.0, 0), target + Vector(0, r + 0.5, 0), 0.6, col, ShapeFlags.NOZBUFFER);
		m_Shapes.AddLine(target + Vector(-r, 0, 0), target + Vector(r, 0, 0), COL_CAM_ARROW, ShapeFlags.NOZBUFFER);
		m_Shapes.AddLine(target + Vector(0, 0, -r), target + Vector(0, 0, r), COL_CAM_ARROW, ShapeFlags.NOZBUFFER);
	}

	//------------------------------------------------------------------------------------------------
	protected void UpdateHud()
	{
		if (m_aItems.IsEmpty())
		{
			SetHud("GZ Swap Review: No manifest found yet.\nRun Phase 0 Dump now, or reload after swaps create Docs/TakistanReview_Manifest.txt.");
			return;
		}

		int acc = 0;
		int inc = 0;
		int pen = 0;
		foreach (GZ_ReviewItem it : m_aItems)
		{
			if (it.m_sStatus == "ACCEPTED")
				acc++;
			else if (it.m_sStatus == "INCORRECT")
				inc++;
			else
				pen++;
		}

		if (m_iCurrent < 0 || m_iCurrent >= m_aItems.Count())
		{
			SetHud(string.Format("GZ Swap Review: %1 items | OK:%2  BAD:%3  LEFT:%4", m_aItems.Count(), acc, inc, pen));
			return;
		}

		GZ_ReviewItem cur = m_aItems[m_iCurrent];
		string noteLine = "";
		if (!cur.m_sNote.IsEmpty())
			noteLine = "\nNote: " + cur.m_sNote;

		string hud = string.Format("GZ Swap Review  [%1 / %2]  Status: %3   (OK:%4  BAD:%5  LEFT:%6)", m_iCurrent + 1, m_aItems.Count(), cur.m_sStatus, acc, inc, pen)
			+ string.Format("\nArea: %1  |  Layer: %2  |  Cat: %3", cur.m_sArea, cur.m_sLayer, cur.m_sCategory)
			+ string.Format("\nSwap: %1  ->  %2\nInfo: %3%4", cur.m_sOldAsset, cur.m_sNewAsset, cur.m_sSummary, noteLine);
		SetHud(hud);
	}

	//------------------------------------------------------------------------------------------------
	protected void LoadManifest()
	{
		m_aItems.Clear();
		string path = MANIFEST_ADDON;
		if (!FileIO.FileExists(path))
			path = MANIFEST_PROFILE;
		if (!FileIO.FileExists(path))
			return;

		FileHandle f = FileIO.OpenFile(path, FileMode.READ);
		if (!f)
			return;

		string line;
		while (f.ReadLine(line) >= 0)
		{
			line.Trim();
			if (line.IsEmpty() || line.IndexOf("#") == 0)
				continue;

			array<string> parts = {};
			line.Split("|", parts, false);
			if (parts.Count() < 13)
				continue;

			GZ_ReviewItem item = new GZ_ReviewItem();
			item.m_iId = parts[0].ToInt();
			item.m_sCategory = parts[1];
			item.m_sArea = parts[2];
			item.m_sLayer = parts[3];
			item.m_sOldAsset = parts[4];
			item.m_sNewAsset = parts[5];
			item.m_vPos = Vector(parts[6].ToFloat(), parts[7].ToFloat(), parts[8].ToFloat());
			item.m_fYaw = parts[9].ToFloat();
			item.m_fRadius = parts[10].ToFloat();
			item.m_fDist = parts[11].ToFloat();
			item.m_sSummary = parts[12];
			item.m_sStatus = "PENDING";
			m_aItems.Insert(item);
		}
		f.Close();
		Print(string.Format("[GZ_REVIEW] Loaded %1 review stops from %2", m_aItems.Count(), path));
	}

	//------------------------------------------------------------------------------------------------
	protected void LoadVerdicts()
	{
		if (!FileIO.FileExists(LOG_FILE))
			return;

		FileHandle f = FileIO.OpenFile(LOG_FILE, FileMode.READ);
		if (!f)
			return;

		map<int, GZ_ReviewItem> byId = new map<int, GZ_ReviewItem>();
		foreach (GZ_ReviewItem it : m_aItems)
			byId.Set(it.m_iId, it);

		string line;
		while (f.ReadLine(line) >= 0)
		{
			line.Trim();
			if (line.IsEmpty() || line.IndexOf("#") == 0)
				continue;

			array<string> parts = {};
			line.Split("|", parts, false);
			if (parts.Count() < 9)
				continue;

			int id = parts[0].ToInt();
			GZ_ReviewItem target = byId.Get(id);
			if (!target)
				continue;

			target.m_sStatus = parts[1];
			target.m_sNote = parts[8];
		}
		f.Close();
	}

	//------------------------------------------------------------------------------------------------
	// Phase 0 Measurement Helper (run once while Takistan is still loaded)
	//------------------------------------------------------------------------------------------------

	protected bool IsPhase0Target(string path)
	{
		if (path.IsEmpty())
			return false;

		if (path.Contains("Takistan"))
			return true;
		if (path.Contains("Prefabs/Rocks/Desert/"))
			return true;
		if (path.Contains("BrickWall_02"))
			return true;
		if (path.Contains("BrickGate_01"))
			return true;
		if (path.Contains("Barracks_E_02"))
			return true;
		if (path.Contains("CanvasCover_Medium"))
			return true;
		if (path.Contains("RG_Road_Asphalt_E_01"))
			return true;
		if (path.Contains("RG_Road_Dirt_01"))
			return true;
		if (path.Contains("RG_TrailGravel_01"))
			return true;
		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected string CollectAncestorChain(BaseContainer src)
	{
		string chain = "";
		BaseContainer cur = src.GetAncestor();
		int guard = 0;
		while (cur && guard < 8)
		{
			string rn = cur.GetResourceName();
			if (!rn.IsEmpty())
			{
				if (!chain.IsEmpty())
					chain += " -> ";
				chain += rn;
			}
			cur = cur.GetAncestor();
			guard++;
		}
		return chain;
	}

	//------------------------------------------------------------------------------------------------
	protected void InspectEntityRecursive(IEntitySource src, map<string, string> seen)
	{
		if (!src)
			return;

		BaseContainer anc = src.GetAncestor();
		string ancPath = "";
		if (anc)
			ancPath = anc.GetResourceName();

		if (IsPhase0Target(ancPath) && !seen.Contains(ancPath))
		{
			string chain = CollectAncestorChain(src);
			string boundsStr = "none";
			string vobjPath = "none";
			string vobjMats = "";

			IEntity ent = m_API.SourceToEntity(src);
			if (ent)
			{
				vector mins, maxs;
				ent.GetBounds(mins, maxs);
				vector sz = maxs - mins;
				boundsStr = string.Format("min=(%1,%2,%3) max=(%4,%5,%6) size=(%7,%8,%9)",
					mins[0], mins[1], mins[2], maxs[0], maxs[1], maxs[2], sz[0], sz[1], sz[2]);

				VObject vo = ent.GetVObject();
				if (vo)
				{
					vobjPath = vo.GetResourceName();
					string mats[64];
					int mc = vo.GetMaterials(mats);
					for (int mi = 0; mi < mc; mi++)
					{
						if (mi > 0)
							vobjMats += ",";
						vobjMats += mats[mi];
					}
				}
			}

			string meshCompId = "";
			string meshObjVar = "";
			string matAssigns = "";
			int cc = src.GetComponentCount();
			for (int c = 0; c < cc; c++)
			{
				IEntityComponentSource comp = src.GetComponent(c);
				if (!comp)
					continue;
				if (comp.GetClassName() == "MeshObject")
				{
					meshCompId = comp.GetName();
					BaseContainer ca = comp.GetAncestor();
					int cGuard = 0;
					while (ca && cGuard < 6)
					{
						string cn = ca.GetName();
						if (!cn.IsEmpty() && !meshCompId.Contains(cn))
							meshCompId += " <- " + cn;
						ca = ca.GetAncestor();
						cGuard++;
					}
					comp.Get("Object", meshObjVar);
					BaseContainerList matList = comp.GetObjectArray("Materials");
					if (matList)
					{
						for (int k = 0; k < matList.Count(); k++)
						{
							BaseContainer ma = matList.Get(k);
							if (!ma)
								continue;
							string sm, am;
							ma.Get("SourceMaterial", sm);
							ma.Get("AssignedMaterial", am);
							if (!matAssigns.IsEmpty())
								matAssigns += "; ";
							matAssigns += sm + "=" + am;
						}
					}
				}
			}

			string extra = "";
			if (src.GetClassName() == "RoadGeneratorEntity")
			{
				for (int rc = 0; rc < src.GetNumChildren(); rc++)
				{
					IEntitySource child = src.GetChild(rc);
					if (child && child.GetClassName() == "RoadEntity")
					{
						string rmat;
						float rw;
						child.Get("Material", rmat);
						child.Get("Width", rw);
						extra += string.Format(" | RoadMat=%1 Width=%2", rmat, rw);
					}
				}
			}
			else if (src.GetClassName() == "WallGeneratorEntity")
			{
				string fo, lo;
				float preP, postP, foP, loP;
				src.Get("FirstObject", fo);
				src.Get("LastObject", lo);
				src.Get("PrePadding", preP);
				src.Get("PostPadding", postP);
				src.Get("FirstObjectPostPadding", foP);
				src.Get("LastObjectPrePadding", loP);
				extra += string.Format(" | WallGen First=%1 Last=%2 Pre=%3 Post=%4 FPost=%5 LPre=%6", fo, lo, preP, postP, foP, loP);
			}

			string record = string.Format("PREFAB: %1\n  Class: %2\n  Chain: %3\n  Bounds: %4", ancPath, src.GetClassName(), chain, boundsStr)
				+ string.Format("\n  MeshCompID: %1 | Object: %2\n  VObj: %3\n  VObjSlots: %4\n  Overrides: %5%6", meshCompId, meshObjVar, vobjPath, vobjMats, matAssigns, extra);
			seen.Set(ancPath, record);
		}

		int childCount = src.GetNumChildren();
		for (int i = 0; i < childCount; i++)
			InspectEntityRecursive(src.GetChild(i), seen);
	}

	[ButtonAttribute("Dump Takistan Info (Phase 0)")]
	protected void DumpTakistanPhase0()
	{
		if (!m_API)
		{
			Print("[GZ_PHASE0] WorldEditorAPI not ready.", LogLevel.ERROR);
			return;
		}

		map<string, string> seen = new map<string, string>();
		int count = m_API.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_API.GetEditorEntity(i);
			if (src)
				InspectEntityRecursive(src, seen);
		}

		FileHandle f = FileIO.OpenFile(DUMP_FILE, FileMode.WRITE);
		if (!f)
		{
			Print("[GZ_PHASE0] Failed to open " + DUMP_FILE, LogLevel.ERROR);
			return;
		}

		f.WriteLine("# Phase 0 Takistan & Vanilla Target Dump (" + seen.Count().ToString() + " unique prefabs)");
		for (int k = 0; k < seen.Count(); k++)
		{
			f.WriteLine(seen.GetElement(k));
			f.WriteLine("");
		}
		f.Close();

		string msg = string.Format("Phase 0 dump complete: %1 unique prefabs written to %2", seen.Count(), DUMP_FILE);
		Print("[GZ_PHASE0] " + msg);
		SetHud(msg);
	}

	//------------------------------------------------------------------------------------------------
	// ArmaTerrainCore House & Building Material Inspector
	//------------------------------------------------------------------------------------------------

	protected bool IsATCHouseTarget(string path)
	{
		if (path.IsEmpty())
			return false;

		if (path.Contains("Prefabs/Structures/Bulding/"))
			return true;
		if (path.Contains("Prefabs/Structures/PrefabComposition/"))
			return true;
		if (path.Contains("Prefabs/Structures/Market/"))
			return true;
		if (path.Contains("Prefabs/Structures/Wall/"))
			return true;
		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected string StripGuidPrefix(string resName)
	{
		int closeIdx = resName.IndexOf("}");
		if (closeIdx >= 0 && closeIdx + 1 < resName.Length())
			return resName.Substring(closeIdx + 1, resName.Length() - closeIdx - 1);
		return resName;
	}

	//------------------------------------------------------------------------------------------------
	protected string OpenAddonTextFile(string resName, out string resolvedPath)
	{
		string rel = StripGuidPrefix(resName);
		array<string> candidates = { "$ArmaTerrainCore:" + rel, "$GRAD_Zuhak:" + rel, "$ArmaReforger:" + rel, resName, rel };
		foreach (string candidate : candidates)
		{
			if (candidate.IsEmpty())
				continue;

			FileHandle fh = FileIO.OpenFile(candidate, FileMode.READ);
			if (!fh)
				continue;

			resolvedPath = candidate;
			string content = "";
			string line;
			int linesRead = 0;
			while (fh.ReadLine(line) >= 0 && linesRead < 400)
			{
				content += line + "\n";
				linesRead++;
			}
			fh.Close();
			return content;
		}
		resolvedPath = "";
		return "";
	}

	//------------------------------------------------------------------------------------------------
	protected void CollectEmatRefsFromText(string text, array<string> outEmats)
	{
		array<string> lines = {};
		text.Split("\n", lines, false);
		foreach (string ln : lines)
		{
			if (!ln.Contains(".emat"))
				continue;

			int q1 = ln.IndexOf("\"");
			while (q1 >= 0)
			{
				string rest = ln.Substring(q1 + 1, ln.Length() - q1 - 1);
				int q2 = rest.IndexOf("\"");
				if (q2 < 0)
					break;

				string tok = rest.Substring(0, q2);
				if (tok.Contains(".emat") && outEmats.Find(tok) < 0)
					outEmats.Insert(tok);

				if (q2 + 1 >= rest.Length())
					break;
				ln = rest.Substring(q2 + 1, rest.Length() - q2 - 1);
				q1 = ln.IndexOf("\"");
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected string FilterRelevantLines(string text)
	{
		string outText = "";
		array<string> lines = {};
		text.Split("\n", lines, false);
		foreach (string ln : lines)
		{
			string t = ln;
			t.Trim();
			if (t.Contains("MeshObject") || t.Contains("Object \"") || t.Contains("SourceMaterial") || t.Contains("AssignedMaterial") || t.Contains("MaterialAssignClass") || t.Contains("SCR_Destructible") || t.Contains("GenericEntity") || t.Contains("StaticModelEntity") || t.Contains("Building "))
			{
				outText += "    " + t + "\n";
			}
		}
		return outText;
	}

	//------------------------------------------------------------------------------------------------
	protected void InspectATCRecursive(IEntitySource src, map<string, string> seenPrefabs, array<string> seenXobs, array<string> seenEmats)
	{
		if (!src)
			return;

		BaseContainer anc = src.GetAncestor();
		string ancPath = "";
		if (anc)
			ancPath = anc.GetResourceName();

		if (IsATCHouseTarget(ancPath) && !seenPrefabs.Contains(ancPath))
		{
			string chain = CollectAncestorChain(src);
			string boundsStr = "none";
			string vobjPath = "none";
			string vobjMats = "";

			IEntity ent = m_API.SourceToEntity(src);
			if (ent)
			{
				vector mins, maxs;
				ent.GetBounds(mins, maxs);
				vector sz = maxs - mins;
				boundsStr = string.Format("size=(%1,%2,%3)", sz[0], sz[1], sz[2]);

				VObject vo = ent.GetVObject();
				if (vo)
				{
					vobjPath = vo.GetResourceName();
					if (!vobjPath.IsEmpty() && seenXobs.Find(vobjPath) < 0)
						seenXobs.Insert(vobjPath);

					string mats[64];
					int mc = vo.GetMaterials(mats);
					for (int mi = 0; mi < mc; mi++)
					{
						if (mi > 0)
							vobjMats += ",";
						vobjMats += mats[mi];
					}
				}
			}

			// Read raw .et text (and immediate ancestor .et) to extract exact MeshObject GUID + material overrides
			string etResolved;
			string etRaw = OpenAddonTextFile(ancPath, etResolved);
			string etSnip = "";
			if (!etRaw.IsEmpty())
			{
				etSnip = FilterRelevantLines(etRaw);
				CollectEmatRefsFromText(etRaw, seenEmats);
			}

			// Also inspect parent .et in chain if MeshObject wasn't directly in leaf .et
			BaseContainer parentAnc = anc.GetAncestor();
			if (parentAnc)
			{
				string pPath = parentAnc.GetResourceName();
				if (!pPath.IsEmpty())
				{
					string pRes;
					string pRaw = OpenAddonTextFile(pPath, pRes);
					if (!pRaw.IsEmpty())
					{
						etSnip += "  [ParentET: " + pPath + "]\n" + FilterRelevantLines(pRaw);
						CollectEmatRefsFromText(pRaw, seenEmats);
					}
				}
			}

			string rec = string.Format("PREFAB: %1\n  Class: %2 | %3\n  Chain: %4", ancPath, src.GetClassName(), boundsStr, chain)
				+ string.Format("\n  VObj: %1\n  VObjSlots: %2\n  ET_Resolved: %3\n  ET_MeshLines:\n%4", vobjPath, vobjMats, etResolved, etSnip);
			seenPrefabs.Set(ancPath, rec);
		}

		int childCount = src.GetNumChildren();
		for (int i = 0; i < childCount; i++)
			InspectATCRecursive(src.GetChild(i), seenPrefabs, seenXobs, seenEmats);
	}

	[ButtonAttribute("Dump ATC Houses")]
	protected void DumpATCHouses()
	{
		if (!m_API)
		{
			Print("[GZ_ATC] WorldEditorAPI not ready.", LogLevel.ERROR);
			return;
		}

		map<string, string> seenPrefabs = new map<string, string>();
		array<string> seenXobs = {};
		array<string> seenEmats = {};

		int count = m_API.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = m_API.GetEditorEntity(i);
			if (src)
				InspectATCRecursive(src, seenPrefabs, seenXobs, seenEmats);
		}

		FileHandle f = FileIO.OpenFile(ATC_DUMP_FILE, FileMode.WRITE);
		if (!f)
		{
			Print("[GZ_ATC] Failed to open " + ATC_DUMP_FILE, LogLevel.ERROR);
			return;
		}

		f.WriteLine(string.Format("# ArmaTerrainCore Houses Dump (%1 prefabs, %2 xobs)", seenPrefabs.Count(), seenXobs.Count()));
		f.WriteLine("========== PREFABS ==========");
		for (int k = 0; k < seenPrefabs.Count(); k++)
		{
			f.WriteLine(seenPrefabs.GetElement(k));
			f.WriteLine("");
		}

		f.WriteLine("========== XOB METAS (MaterialAssigns) ==========");
		for (int xi = 0; xi < seenXobs.Count(); xi++)
		{
			string xobPath = seenXobs[xi];
			string xRes;
			string metaRaw = OpenAddonTextFile(xobPath + ".meta", xRes);
			f.WriteLine("XOB: " + xobPath + " | Meta: " + xRes);
			if (!metaRaw.IsEmpty())
			{
				CollectEmatRefsFromText(metaRaw, seenEmats);
				f.WriteLine(FilterRelevantLines(metaRaw));
			}
		}

		f.WriteLine("========== EMAT FILES (" + seenEmats.Count().ToString() + ") ==========");
		for (int ei = 0; ei < seenEmats.Count(); ei++)
		{
			string emPath = seenEmats[ei];
			string eRes;
			string emRaw = OpenAddonTextFile(emPath, eRes);
			f.WriteLine("EMAT: " + emPath + " | Resolved: " + eRes);
			if (!emRaw.IsEmpty())
				f.WriteLine(emRaw);
			f.WriteLine("---");
		}
		f.Close();

		string msg = string.Format("ATC Houses dump complete: %1 prefabs, %2 xobs, %3 emats -> %4", seenPrefabs.Count(), seenXobs.Count(), seenEmats.Count(), ATC_DUMP_FILE);
		Print("[GZ_ATC] " + msg);
		SetHud(msg);
	}
}
#endif
