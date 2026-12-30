//! One tip water drips from
class GZ_DripTip
{
	vector m_vTop;          // world position of the tip
	float m_fPeriod;        // s between two drops; a tip keeps its own rhythm
	float m_fNext;          // world time the next drop starts to swell
	int m_iState;           // 0 = waiting, 1 = the drop swells at the tip, 2 = it falls
	float m_fSince;         // world time the state began
	float m_fFall;          // m to the ground
	vector m_vNormal;       // of the ground
	bool m_bOnBody;         // the drop lands on somebody: no ring
	IEntity m_Drop;
}

[ComponentEditorProps(category: "GameScripted/Tunnels", description: "Water drips from the tips of a stalactite: a drop swells, falls to the ground below, and is heard where it lands")]
class GZ_DripComponentClass : ScriptComponentClass
{
}

//! Sits on the stalactite and straw prefabs (Prefabs/Tunnels/Caves/Deco), nothing has to be placed by hand.
//! Which tips are wet and how fast they drip follows from their position, so it is the same on every machine.
//! Runs on every machine by itself and only near the camera; nothing goes over the network.
class GZ_DripComponent : ScriptComponent
{
	[Attribute("", UIWidgets.EditBox, "Tips in the model's own space: x y z;x y z (from Docs/blender/cave_drip_tips.py)", category: "Drip")]
	protected string m_sTips;

	[Attribute("0.5", UIWidgets.Slider, "Share of the tips that are wet", "0 1 0.05", category: "Drip")]
	protected float m_fWet;

	[Attribute("3", UIWidgets.Slider, "Fastest tip: s between two drops", "0.5 60 0.5", category: "Drip")]
	protected float m_fFast;

	[Attribute("35", UIWidgets.Slider, "Slowest tip: s between two drops", "1 240 1", category: "Drip")]
	protected float m_fSlow;

	[Attribute("35", UIWidgets.Slider, "Drops fall and sound while the camera is closer than this (m)", "5 100 1", category: "Drip")]
	protected float m_fRange;

	[Attribute("18", UIWidgets.Slider, "The drop and its ring are drawn closer than this (m)", "2 60 1", category: "Drip")]
	protected float m_fSee;

	[Attribute("1", UIWidgets.Slider, "Size of the drop", "0.1 10 0.1", category: "Drip")]
	protected float m_fSize;

	[Attribute("", UIWidgets.ResourceNamePicker, "Model of the falling drop", "et", category: "Drip")]
	protected ResourceName m_rDrop;

	[Attribute("", UIWidgets.ResourceNamePicker, "Particle where it lands", "ptc", category: "Drip")]
	protected ResourceName m_rRing;

	[Attribute("", UIWidgets.ResourceNamePicker, "Sound where it lands", "acp", category: "Drip")]
	protected ResourceName m_rSound;

	[Attribute("SOUND_CAVE_DRIP", UIWidgets.EditBox, "Sound event", category: "Drip")]
	protected string m_sEvent;

	[Attribute("0", UIWidgets.CheckBox, "Write every drop to the log", category: "Debug")]
	protected bool m_bLog;

	protected static const float SWELL_SEC = 1.6;
	protected static const float MIN_FALL = 0.35;   // shorter: the tip hangs in a floor, a wall or its own column
	protected static const float MAX_FALL = 40;
	protected static const int CHECK_MS = 500;

	protected static ref array<GZ_DripComponent> s_aAll = {};
	protected static ArmaReforgerScripted s_TickGame;

	protected ref array<ref GZ_DripTip> m_aTips;
	protected bool m_bNear;
	protected static bool s_bBelow;                 // the camera is below ground: nobody hears the drips on the hill above

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);
		if (System.IsConsoleApp() || !GZ_Play.In(owner) || m_sTips.IsEmpty())
			return;

		s_aAll.Insert(this);
		ArmaReforgerScripted game = GetGame();
		if (s_TickGame == game)
			return;

		s_TickGame = game;
		game.GetCallqueue().CallLater(CheckAll, CHECK_MS, true);
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		if (s_aAll)
			s_aAll.RemoveItem(this);

		BaseWorld world = owner.GetWorld();
		if (world && !world.IsDestroying())
			Rest();

		super.OnDelete(owner);
	}

	//------------------------------------------------------------------------------------------------
	//! The play world is gone (GZ_Play): its entities may already be freed
	static void ForgetWorld()
	{
		s_aAll.Clear();
	}

	//------------------------------------------------------------------------------------------------
	protected static void CheckAll()
	{
		if (GZ_Play.Gone() || s_aAll.IsEmpty())
			return;

		BaseWorld world = GetGame().GetWorld();
		vector camera[4];
		world.GetCurrentCamera(camera);
		s_bBelow = world.GetSurfaceY(camera[3][0], camera[3][2]) > camera[3][1];
		foreach (GZ_DripComponent drip : s_aAll)
		{
			if (drip)
				drip.CheckNear(camera[3]);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void CheckNear(vector camera)
	{
		IEntity owner = GetOwner();
		float away = vector.Distance(camera, owner.GetOrigin());
		if (!m_bNear && away < m_fRange)
		{
			m_bNear = true;
			if (!m_aTips)
				Wake(owner);

			if (m_aTips.IsEmpty())
				return;

			owner.SetFlags(EntityFlags.ACTIVE, false);
			SetEventMask(owner, EntityEvent.FRAME);
			return;
		}

		if (m_bNear && away > m_fRange + 4)
		{
			m_bNear = false;
			ClearEventMask(owner, EntityEvent.FRAME);
			Rest();
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Picks the wet tips and their rhythm
	protected void Wake(IEntity owner)
	{
		m_aTips = {};
		float now = owner.GetWorld().GetWorldTime() * 0.001;
		vector at = owner.GetOrigin();
		RandomGenerator rnd = new RandomGenerator();
		rnd.SetSeed(Math.AbsInt(at[0] * 131 + at[1] * 977 + at[2] * 409));
		array<string> tips = {};
		m_sTips.Split(";", tips, true);
		foreach (string text : tips)
		{
			// every draw happens for every tip, so changing the share does not change the rhythm of the others
			float wet = rnd.RandFloat01();
			float slow = rnd.RandFloat01();
			float start = rnd.RandFloat01();
			if (wet > m_fWet)
				continue;

			GZ_DripTip tip = new GZ_DripTip();
			tip.m_vTop = owner.CoordToParent(text.ToVector());
			tip.m_fPeriod = m_fFast * Math.Pow(m_fSlow / m_fFast, slow);
			tip.m_fNext = now + start * tip.m_fPeriod;
			if (!Ground(owner, tip))
				continue;

			m_aTips.Insert(tip);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! How far the drop falls and onto what
	protected bool Ground(IEntity owner, GZ_DripTip tip)
	{
		TraceParam trace = new TraceParam();
		trace.Start = tip.m_vTop - "0 0.04 0";
		trace.End = trace.Start - Vector(0, MAX_FALL, 0);
		trace.Flags = TraceFlags.ENTS | TraceFlags.WORLD;
		float part = owner.GetWorld().TraceMove(trace, null);
		if (part >= 1)
			return false;

		tip.m_fFall = 0.04 + part * MAX_FALL;
		tip.m_vNormal = trace.TraceNorm;
		tip.m_bOnBody = trace.TraceEnt && ChimeraCharacter.Cast(trace.TraceEnt);
		return tip.m_fFall > MIN_FALL;
	}

	//------------------------------------------------------------------------------------------------
	override void EOnFrame(IEntity owner, float timeSlice)
	{
		if (GZ_Play.Gone() || !m_aTips)
			return;

		float now = owner.GetWorld().GetWorldTime() * 0.001;
		foreach (GZ_DripTip tip : m_aTips)
		{
			if (tip.m_iState == 0)
			{
				if (now >= tip.m_fNext)
					Swell(owner, tip, now);

				continue;
			}

			float age = now - tip.m_fSince;
			if (tip.m_iState == 1)
			{
				if (tip.m_Drop)
					tip.m_Drop.SetScale(m_fSize * (0.25 + 0.75 * Math.Min(1, age / SWELL_SEC)));

				if (age >= SWELL_SEC)
					Release(owner, tip, now);

				continue;
			}

			float fallen = 4.905 * age * age;
			if (fallen >= tip.m_fFall)
			{
				Land(owner, tip, now);
				continue;
			}

			if (tip.m_Drop)
			{
				tip.m_Drop.SetOrigin(tip.m_vTop - Vector(0, fallen, 0));
				tip.m_Drop.Update();
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void Swell(IEntity owner, GZ_DripTip tip, float now)
	{
		tip.m_iState = 1;
		tip.m_fSince = now;
		vector camera[4];
		owner.GetWorld().GetCurrentCamera(camera);
		if (vector.Distance(camera[3], tip.m_vTop) > m_fSee || m_rDrop.IsEmpty())
			return;

		Resource res = Resource.Load(m_rDrop);
		if (!res || !res.IsValid())
			return;

		EntitySpawnParams params = new EntitySpawnParams();
		params.TransformMode = ETransformMode.WORLD;
		Math3D.MatrixIdentity4(params.Transform);
		params.Transform[3] = tip.m_vTop;
		tip.m_Drop = GetGame().SpawnEntityPrefabLocal(res, owner.GetWorld(), params);
		if (tip.m_Drop)
			tip.m_Drop.SetScale(m_fSize * 0.25);
	}

	//------------------------------------------------------------------------------------------------
	protected void Release(IEntity owner, GZ_DripTip tip, float now)
	{
		// looked up again for every drop: somebody may stand below, or something was put there
		if (!Ground(owner, tip))
		{
			Take(tip);
			tip.m_iState = 0;
			tip.m_fNext = now + tip.m_fPeriod;
			return;
		}

		tip.m_iState = 2;
		tip.m_fSince = now;
	}

	//------------------------------------------------------------------------------------------------
	protected void Land(IEntity owner, GZ_DripTip tip, float now)
	{
		bool seen = tip.m_Drop != null;
		Take(tip);
		tip.m_iState = 0;
		// the rhythm of a real drip is steady, but not a clock
		tip.m_fNext = now + Math.Max(0.1, tip.m_fPeriod * Math.RandomFloat(0.93, 1.07) - SWELL_SEC);
		vector mat[4];
		Math3D.MatrixIdentity4(mat);
		mat[3] = tip.m_vTop - Vector(0, tip.m_fFall - 0.01, 0);
		if (m_bLog)
			Print("GZ_Drip: fell " + tip.m_fFall + " m to " + mat[3] + ", every " + tip.m_fPeriod + " s, seen " + seen);

		if (s_bBelow && !m_rSound.IsEmpty())
			AudioSystem.PlayEvent(m_rSound, m_sEvent, mat);

		if (!seen || tip.m_bOnBody || m_rRing.IsEmpty() || tip.m_vNormal[1] < 0.5)
			return;

		ParticleEffectEntitySpawnParams params = new ParticleEffectEntitySpawnParams();
		params.TargetWorld = owner.GetWorld();
		params.TransformMode = ETransformMode.WORLD;
		params.UseFrameEvent = true;
		Math3D.MatrixIdentity4(params.Transform);
		params.Transform[3] = mat[3];
		ParticleEffectEntity.SpawnParticleEffect(m_rRing, params);
	}

	//------------------------------------------------------------------------------------------------
	protected void Take(GZ_DripTip tip)
	{
		if (tip.m_Drop)
			SCR_EntityHelper.DeleteEntityAndChildren(tip.m_Drop);

		tip.m_Drop = null;
	}

	//------------------------------------------------------------------------------------------------
	//! The camera is far away: no drop stays in the air
	protected void Rest()
	{
		if (!m_aTips)
			return;

		foreach (GZ_DripTip tip : m_aTips)
		{
			Take(tip);
			tip.m_iState = 0;
		}
	}
}
