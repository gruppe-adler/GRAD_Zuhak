//! What kind of bat lives in a roost: how fast and how restless it flies
enum GZ_EBatArchetype
{
	FLUTTERER, //!< horseshoe bats: hang free and alone, wrapped in their wings
	COLONY,    //!< mouse-eared and long-fingered bats: hang packed together
	FAST_AIR   //!< free-tailed bats and noctules
}

//! One place on the ceiling
class GZ_BatPlace
{
	vector m_aMatrix[4];
}

[EntityEditorProps(category: "GameScripted/Bats", description: "Bat roost. Put it anywhere in a cave or a tunnel room: the bats look for the ceiling above it themselves", color: "120 90 200 255")]
class GZ_BatRoostEntityClass : GenericEntityClass
{
}

//! A place where bats hang (Docs/BatKit_Concept.md). Shots, explosions, people and flashlights startle them: a few or all let go,
//! circle through the room and hang up again after a while (GZ_BatFlight).
//! The groups are put up on every machine by itself, at the same places everywhere because the places follow from the
//! position of the roost. Nothing goes over the network.
class GZ_BatRoostEntity : GenericEntity
{
	[Attribute("1", UIWidgets.ComboBox, "Kind of bat", enumType: GZ_EBatArchetype, category: "Roost")]
	protected GZ_EBatArchetype m_eArchetype;

	[Attribute("", UIWidgets.ResourceAssignArray, "Groups that hang here, picked in turn", "et", category: "Roost")]
	protected ref array<ResourceName> m_aGroups;

	[Attribute("4", UIWidgets.Slider, "Number of groups", "1 40 1", category: "Roost")]
	protected int m_iGroups;

	[Attribute("0", UIWidgets.EditBox, "Seed of the arrangement, 0 = from the position", category: "Roost")]
	protected int m_iSeed;

	[Attribute("3", UIWidgets.Slider, "The groups hang within this distance of the marker (m)", "0 12 0.1", category: "Ceiling")]
	protected float m_fRadius;

	[Attribute("0.3", UIWidgets.Slider, "Distance between two groups (m)", "0.05 3 0.01", category: "Ceiling")]
	protected float m_fApart;

	[Attribute("0.13", UIWidgets.Slider, "Half the width of a group (m): the ceiling has to be even over this width", "0.02 0.5 0.01", category: "Ceiling")]
	protected float m_fHalfWidth;

	[Attribute("14", UIWidgets.Slider, "The ceiling is looked for up to this height above the marker (m)", "1 40 0.5", category: "Ceiling")]
	protected float m_fCeiling;

	[Attribute("1.8", UIWidgets.Slider, "Bats do not hang lower than this above the floor (m)", "0 6 0.1", category: "Ceiling")]
	protected float m_fClearance;

	[Attribute("40", UIWidgets.Slider, "Steepest ceiling they hang on (degrees)", "0 80 1", category: "Ceiling")]
	protected float m_fSlope;

	[Attribute("70", UIWidgets.Slider, "The bats exist while the camera is closer than this (m)", "10 300 5", category: "Roost")]
	protected float m_fDrawDistance;

	[Attribute("", UIWidgets.EditBox, "Sound event of the whole colony, runs all the time. Empty = none", category: "Sound")]
	protected string m_sLoop;

	[Attribute("", UIWidgets.EditBox, "Sound event of a single bat, now and then. Empty = none", category: "Sound")]
	protected string m_sChirp;

	[Attribute("12", UIWidgets.Slider, "Pause between two single calls (s), on average", "2 120 1", category: "Sound")]
	protected float m_fChirpPause;

	[Attribute("1", UIWidgets.CheckBox, "The bats can be startled and fly", category: "Startle")]
	protected bool m_bStartle;

	[Attribute("60", UIWidgets.Slider, "Most bats in the air at once. If more hang here, each of them stands for several", "4 120 1", category: "Startle")]
	protected int m_iFlyers;

	[Attribute("14", UIWidgets.Slider, "They circle within this distance of the roost (m)", "4 40 1", category: "Startle")]
	protected float m_fFlyRadius;

	[Attribute("8", UIWidgets.Slider, "They notice people closer than this (m), 0 = never. Walking quietly takes a while to disturb them, running does not", "0 30 0.5", category: "Startle")]
	protected float m_fNotice;

	[Attribute("18", UIWidgets.Slider, "They notice a flashlight pointed at them closer than this (m), 0 = never", "0 50 1", category: "Startle")]
	protected float m_fLightRange;

	[Attribute("60", UIWidgets.Slider, "A shot closer than this (m) scares all of them, an explosion from two and a half times as far, 0 = never", "0 300 5", category: "Startle")]
	protected float m_fShotRange;

	[Attribute("120", UIWidgets.Slider, "They stay in the air at least this long after the last fright (s)", "10 600 10", category: "Startle")]
	protected float m_fCalmTime;

	[Attribute("1", UIWidgets.CheckBox, "Bullets and explosions hit these bats", category: "Hits")]
	protected bool m_bHits;

	[Attribute("1", UIWidgets.CheckBox, "Killed bats are missing until the world is loaded again. Off = all are back once the players have been far away", category: "Hits")]
	protected bool m_bStayDead;

	[Attribute("", UIWidgets.EditBox, "Sound event of the bats in the air. Empty = none", category: "Sound")]
	protected string m_sFlight;

	[Attribute("0", UIWidgets.CheckBox, "Write to the log where the groups hang and what startles them", category: "Debug")]
	protected bool m_bLog;

	protected static const float CHECK_SEC = 1.0;
	protected static const int TRIES = 40;      // places looked at for each group
	protected static const float STEP = 0.785398; // an eighth of a circle
	protected static const float DEEP = 0.045;  // a group may reach this far into an uneven ceiling
	protected static const float SENSE_SEC = 0.25;
	protected static const float CALM_DOWN = 0.05;   // unrest that fades in a second
	protected static const float RESTLESS = 0.35;    // unrest at which the first ones let go

	protected ref array<IEntity> m_aBats = {};
	protected ref array<vector> m_aPlaces = {};
	protected ref RandomGenerator m_Rnd = new RandomGenerator();
	protected ref TraceParam m_Trace = new TraceParam();
	protected SoundComponent m_Sound;
	protected AudioHandle m_Loop = AudioHandle.Invalid;
	protected int m_iFails;
	protected float m_fNextChirp;
	protected float m_fCheckWait;
	protected ref GZ_BatFlight m_Flight;
	protected AudioHandle m_Air = AudioHandle.Invalid;
	protected ref array<IEntity> m_aPeople = {};
	protected ref array<vector> m_aBodies = {};      // where they stand
	protected ref array<vector> m_aBefore = {};
	protected ref array<IEntity> m_aBeforeWho = {};
	protected float m_fSenseWait;
	protected float m_fUnrest;                       // 0 = asleep, 1 = all of them let go
	protected float m_fNextRestless;
	protected float m_fTell;                         // s until the neighbours hear them
	protected bool m_bAllUp;
	protected ref array<int> m_aGone = {};           // the dead, group * 1000 + bat
	protected float m_fScream;                       // s they go on screaming
	protected float m_fNextScream;

	//------------------------------------------------------------------------------------------------
	void GZ_BatRoostEntity(IEntitySource src, IEntity parent)
	{
		SetEventMask(EntityEvent.INIT);
	}

	//------------------------------------------------------------------------------------------------
	void ~GZ_BatRoostEntity()
	{
		// a closing world removes the bats itself
		GZ_BatSenses.Remove(this);
		BaseWorld world = GetWorld();
		if (world && !world.IsDestroying())
			Clear();
	}

	//------------------------------------------------------------------------------------------------
	override protected void EOnInit(IEntity owner)
	{
		if (System.IsConsoleApp() || !GZ_Play.In(owner) || !m_aGroups || m_aGroups.IsEmpty())
			return;

		m_Sound = SoundComponent.Cast(FindComponent(SoundComponent));
		m_fCheckWait = CHECK_SEC;
		SetFlags(EntityFlags.ACTIVE, false);
		SetEventMask(EntityEvent.FRAME);
	}

	//------------------------------------------------------------------------------------------------
	override protected void EOnFrame(IEntity owner, float timeSlice)
	{
		if (GZ_Play.Gone())
			return;

		if (m_Flight)
		{
			GZ_BatSenses.Watch(GetWorld().GetWorldTime() * 0.001);
			Fly(timeSlice);
		}

		m_fCheckWait -= timeSlice;
		if (m_fCheckWait > 0)
			return;

		m_fCheckWait = CHECK_SEC;
		Check();
	}

	//------------------------------------------------------------------------------------------------
	//! Once a second: bats and sound only exist near the camera
	protected void Check()
	{
		vector camera[4];
		GetWorld().GetCurrentCamera(camera);
		float away = vector.Distance(camera[3], GetOrigin());
		if (away > m_fDrawDistance + 10)
		{
			if (!m_aBats.IsEmpty())
				Clear();

			m_iFails = 0;
			return;
		}

		if (m_aBats.IsEmpty())
		{
			// the room around the roost may not be loaded yet: after ten misses it is only tried now and then
			if (away > m_fDrawDistance || (m_iFails > 10 && m_iFails % 15 != 0))
			{
				m_iFails++;
				return;
			}

			Hang();
			if (m_aBats.IsEmpty())
			{
				m_iFails++;
				if (m_iFails == 10)
					Print("[GZ_BatRoost] no ceiling found above " + GetOrigin(), LogLevel.WARNING);

				return;
			}
		}

		Sing();
	}

	//------------------------------------------------------------------------------------------------
	protected void Sing()
	{
		if (!m_Sound)
			return;

		// all dead: silence
		if (m_Flight && m_Flight.Living() == 0 && !m_Flight.m_aGroups.IsEmpty() && !m_Flight.m_aGroups[m_Flight.m_aGroups.Count() - 1].m_aSpots.IsEmpty())
		{
			if (m_Loop != AudioHandle.Invalid)
				AudioSystem.TerminateSoundFadeOut(m_Loop, true, 1);
			if (m_Air != AudioHandle.Invalid)
				AudioSystem.TerminateSoundFadeOut(m_Air, true, 1);
			m_Loop = AudioHandle.Invalid;
			m_Air = AudioHandle.Invalid;
			return;
		}

		vector at[4];
		Math3D.MatrixIdentity4(at);
		if (!m_sLoop.IsEmpty() && m_Loop == AudioHandle.Invalid)
		{
			at[3] = m_aPlaces[0] - vector.Up * 0.1;
			m_Loop = m_Sound.SoundEventTransform(m_sLoop, at);
		}

		if (!m_sFlight.IsEmpty() && m_Flight)
		{
			// the recording is a crowd: a handful of bats makes no such noise
			if (m_Flight.m_iUp > 15)
			{
				at[3] = m_Flight.Centre(GetOrigin());
				if (m_Air == AudioHandle.Invalid)
					m_Air = m_Sound.SoundEventTransform(m_sFlight, at);
				else
					AudioSystem.SetSoundTransformation(m_Air, at);
			}
			else if (m_Air != AudioHandle.Invalid)
			{
				AudioSystem.TerminateSoundFadeOut(m_Air, true, 3);
				m_Air = AudioHandle.Invalid;
			}
		}

		if (m_sChirp.IsEmpty())
			return;

		// restless bats call more often
		float pause = m_fChirpPause;
		if (m_fUnrest > 0.1)
			pause = Math.Max(pause * (1 - m_fUnrest * 0.8), 1.5);
		float now = GetWorld().GetWorldTime() * 0.001;
		m_fNextChirp = Math.Min(m_fNextChirp, now + pause * 1.6);
		if (m_fNextChirp > 0 && now >= m_fNextChirp)
		{
			at[3] = m_aPlaces.GetRandomElement() - vector.Up * 0.1;
			m_Sound.SoundEventTransform(m_sChirp, at);
		}

		if (now >= m_fNextChirp)
			m_fNextChirp = now + pause * Math.RandomFloat(0.4, 1.6);
	}

	//------------------------------------------------------------------------------------------------
	protected void Clear()
	{
		if (m_Loop != AudioHandle.Invalid)
			AudioSystem.TerminateSoundFadeOut(m_Loop, true, 1);

		m_Loop = AudioHandle.Invalid;
		if (m_Air != AudioHandle.Invalid)
			AudioSystem.TerminateSoundFadeOut(m_Air, true, 1);

		m_Air = AudioHandle.Invalid;
		if (m_Flight)
			m_Flight.Clear();

		m_Flight = null;
		m_fUnrest = 0;
		m_bAllUp = false;
		foreach (IEntity bat : m_aBats)
		{
			if (bat)
				SCR_EntityHelper.DeleteEntityAndChildren(bat);
		}

		m_aBats.Clear();
		m_aPlaces.Clear();
	}

	//------------------------------------------------------------------------------------------------
	//! Looks for the places and puts the groups there
	protected void Hang()
	{
		array<ref GZ_BatPlace> places = {};
		array<ResourceName> names = {};
		FindPlaces(places);
		foreach (int i, GZ_BatPlace place : places)
		{
			Resource resource = Resource.Load(m_aGroups[i % m_aGroups.Count()]);
			if (!resource || !resource.IsValid())
				continue;

			EntitySpawnParams params = new EntitySpawnParams();
			params.TransformMode = ETransformMode.WORLD;
			for (int k = 0; k < 4; k++)
			{
				params.Transform[k] = place.m_aMatrix[k];
			}

			IEntity bat = GetGame().SpawnEntityPrefabLocal(resource, GetWorld(), params);
			if (!bat)
				continue;

			m_aBats.Insert(bat);
			m_aPlaces.Insert(place.m_aMatrix[3]);
			names.Insert(m_aGroups[i % m_aGroups.Count()]);
		}

		if (m_bStartle && !m_aBats.IsEmpty())
		{
			m_Flight = new GZ_BatFlight();
			if (m_bStayDead)
				m_Flight.m_aGone = m_aGone;
			m_Flight.Start(GetWorld(), GetOrigin(), m_aBats, names, m_eArchetype, Seed(), m_iFlyers, m_fFlyRadius);
			GZ_BatSenses.Add(this);
		}

		if (m_bLog)
			Print(string.Format("[GZ_BatRoost] %1 of %2 groups hang at %3", m_aBats.Count(), m_iGroups, GetOrigin()));
	}

	//------------------------------------------------------------------------------------------------
	protected int Seed()
	{
		vector home = GetOrigin();
		if (m_iSeed != 0)
			return m_iSeed;
		return 1 + Math.AbsInt(home[0] * 131 + home[1] * 17 + home[2] * 71);
	}

	//------------------------------------------------------------------------------------------------
	//! Every frame: the bats in the air, and what disturbs the others
	protected void Fly(float dt)
	{
		bool busy = m_Flight.Prepare();
		if (busy && m_bLog && m_Flight.m_Room.m_bReady && m_Flight.m_aFlyers.Count() == 1)
			Print("[GZ_BatRoost] " + GetOrigin() + ": " + m_Flight.m_Room.Report());

		m_Flight.Frame(dt, m_aBodies);
		Scream(dt);
		m_fSenseWait -= dt;
		if (m_fSenseWait > 0)
			return;

		Sense(SENSE_SEC - m_fSenseWait);
		m_fSenseWait = SENSE_SEC;
	}

	//------------------------------------------------------------------------------------------------
	//! Four times a second: people and their lights
	protected void Sense(float dt)
	{
		m_aBeforeWho.Copy(m_aPeople);
		m_aBefore.Copy(m_aBodies);
		m_aPeople.Clear();
		m_aBodies.Clear();
		GetWorld().QueryEntitiesBySphere(GetOrigin(), Math.Max(m_fNotice, m_fLightRange) + m_fRadius, AddPerson, null, EQueryEntitiesFlags.DYNAMIC | EQueryEntitiesFlags.WITH_OBJECT);

		float more = 0;
		string why = "";
		vector from = GetOrigin();
		foreach (int i, IEntity person : m_aPeople)
		{
			float away = Nearest(m_aBodies[i] + "0 1.5 0");
			int k = m_aBeforeWho.Find(person);
			if (k != -1 && away < m_fNotice)
			{
				float speed = vector.Distance(m_aBefore[k], m_aBodies[i]) / Math.Max(dt, 0.05);
				float near = 1 - away / m_fNotice;
				float step = 0.012;                 // stands or creeps
				if (speed > 3.4)
					step = 0.75;                    // runs
				else if (speed > 1.6)
					step = 0.22;                    // walks
				else if (speed > 0.4)
					step = 0.06;
				if (step * near * dt > more)
				{
					more = step * near * dt;
					why = "steps";
					from = m_aBodies[i];
				}
			}

			vector lamp;
			vector dir;
			if (m_fLightRange > 0 && GZ_BatSenses.Light(person, lamp, dir))
			{
				float lit = Lit(lamp, dir) * dt;
				if (lit > more)
				{
					more = lit;
					why = "light";
					from = lamp;
				}
			}
		}

		m_fUnrest = Math.Clamp(m_fUnrest + more - CALM_DOWN * dt, 0, 1.5);
		if (m_fTell > 0)
		{
			m_fTell -= dt;
			if (m_fTell <= 0)
				GZ_BatSenses.Noise(GetOrigin(), 0.15, this);
		}
		React(from, why, more > CALM_DOWN * dt);
	}

	//------------------------------------------------------------------------------------------------
	protected bool AddPerson(IEntity e)
	{
		ChimeraCharacter person = ChimeraCharacter.Cast(e);
		if (!person)
			return true;
		CharacterControllerComponent control = person.GetCharacterController();
		if (control && control.IsDead())
			return true;
		m_aPeople.Insert(person);
		m_aBodies.Insert(person.GetOrigin());
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected float Nearest(vector pos)
	{
		float least = 1000000;
		foreach (vector place : m_aPlaces)
		{
			least = Math.Min(least, vector.DistanceSq(place, pos));
		}
		return Math.Sqrt(least);
	}

	//------------------------------------------------------------------------------------------------
	//! \return unrest per second from this lamp
	protected float Lit(vector lamp, vector dir)
	{
		float most = 0;
		foreach (vector place : m_aPlaces)
		{
			vector to = place - "0 0.12 0" - lamp;
			float away = to.Length();
			if (away > m_fLightRange || away < 0.1)
				continue;
			float centre = vector.Dot(to, dir) / away;
			if (centre < 0.94)
				continue;
			float bright = (1 - away / m_fLightRange) * Math.Clamp((centre - 0.94) / 0.04, 0.3, 1);
			if (bright <= most)
				continue;
			vector hit;
			vector normal;
			if (Trace(lamp + to * (0.4 / Math.Max(away, 0.4)), place - "0 0.2 0", hit, normal))
				continue;
			most = bright;
		}
		return most * 0.45;
	}

	//------------------------------------------------------------------------------------------------
	//! Calls from all over the room, one after the other
	protected void Scream(float dt)
	{
		if (m_fScream <= 0)
			return;
		m_fScream -= dt;
		m_fNextScream -= dt;
		if (m_fNextScream > 0 || m_sChirp.IsEmpty() || !m_Sound || m_aPlaces.IsEmpty() || m_Flight.Living() == 0)
			return;
		m_fNextScream = Math.RandomFloat(0.08, 0.3);
		vector at[4];
		Math3D.MatrixIdentity4(at);
		at[3] = m_aPlaces.GetRandomElement() - Vector(Math.RandomFloat(-1, 1), Math.RandomFloat(0.1, 1.5), Math.RandomFloat(-1, 1));
		m_Sound.SoundEventTransform(m_sChirp, at);
	}

	//------------------------------------------------------------------------------------------------
	//! A bullet was fired
	//! \param heavy  12.7 mm and more: nothing is left of a bat
	void Shot(vector from, vector dir, IEntity shooter, bool heavy)
	{
		if (!m_Flight || !m_bHits || vector.Distance(from, GetOrigin()) > 150)
			return;
		m_Trace.Start = from;
		m_Trace.End = from + dir * 150;
		m_Trace.Exclude = shooter;
		float far = GetWorld().TraceMove(m_Trace, null) * 150;
		m_Trace.Exclude = null;
		int hits = m_Flight.Shot(from, dir, far, heavy);
		if (hits == 0)
			return;
		m_fScream = Math.Max(m_fScream, 1);
		if (m_bLog)
			Print("[GZ_BatRoost] " + GetOrigin() + ": a bullet hit " + hits + ", " + m_Flight.Living() + " left");
	}

	//------------------------------------------------------------------------------------------------
	//! \param radius  m, 4 = a hand grenade
	void Blast(vector pos, float radius)
	{
		if (!m_Flight || !m_bHits || Nearest(pos) > radius * 2.8 + 12)
			return;
		int hits = m_Flight.Blast(pos, radius);
		m_Flight.m_fPanic = 1;
		m_bAllUp = false;		// those that still hang there let go too, even if others are in the air
		m_fScream = 5;
		if (m_bLog)
			Print("[GZ_BatRoost] " + GetOrigin() + ": an explosion hit " + hits + ", " + m_Flight.Living() + " left");
	}

	//------------------------------------------------------------------------------------------------
	//! \param loud  1 = a shot, more = heard from further away, less than 0.5 = only makes them restless
	void Hear(vector pos, float loud)
	{
		if (!m_Flight || m_fShotRange <= 0)
			return;
		float away = Nearest(pos);
		if (loud < 0.5)
		{
			if (away < 14)
				m_fUnrest = Math.Min(m_fUnrest + 0.7, 1.5);
			return;
		}
		if (away > m_fShotRange * loud)
			return;
		m_fUnrest = 1.5;
		React(pos, "noise", true);
	}

	//------------------------------------------------------------------------------------------------
	protected void React(vector from, string why, bool disturbed)
	{
		if (m_bAllUp)
		{
			if (disturbed && m_fUnrest > RESTLESS)
				m_Flight.Unrest(m_fCalmTime * Math.Min(m_fUnrest, 1));
			if (m_Flight.m_iUp == 0 && m_fUnrest < RESTLESS)
				m_bAllUp = false;
		}

		if (m_fUnrest >= 1 && !m_bAllUp)
		{
			if (!m_Flight.CanFly())
				return;
			m_bAllUp = true;
			m_fTell = 1;
			m_Flight.Startle(1, from, -1, m_fCalmTime);
			m_Flight.m_fPanic = 0;
			m_Flight.Unrest(m_fCalmTime);
			if (m_bLog)
				Print("[GZ_BatRoost] " + GetOrigin() + ": all let go, " + why);
			return;
		}

		if (m_fUnrest < RESTLESS || m_bAllUp || !disturbed || GetWorld().GetWorldTime() * 0.001 < m_fNextRestless)
			return;

		// the group closest to it loses a few
		int near = 0;
		float least = 1000000;
		foreach (int i, vector place : m_aPlaces)
		{
			float away = vector.DistanceSq(place, from);
			if (away < least)
			{
				least = away;
				near = i;
			}
		}
		m_fNextRestless = GetWorld().GetWorldTime() * 0.001 + 3;
		m_Flight.Startle(0.05 + 0.2 * m_fUnrest, from, near, 14);
		if (m_bLog)
			Print("[GZ_BatRoost] " + GetOrigin() + ": a few let go, " + why + ", unrest " + m_fUnrest);
	}

	//------------------------------------------------------------------------------------------------
	//! Transforms (three axes and the position) for the groups. The first one takes the best place near the marker, the others join it
	protected void FindPlaces(notnull array<ref GZ_BatPlace> places)
	{
		vector home = GetOrigin();
		m_Rnd.SetSeed(Seed());
		for (int i = 0; i < m_iGroups; i++)
		{
			GZ_BatPlace best;
			float bestScore = -1000;
			for (int k = 0; k < TRIES; k++)
			{
				vector from = home;
				float reach = m_fRadius;
				if (i > 0)
				{
					GZ_BatPlace near = places[m_Rnd.RandInt(0, places.Count())];
					from = near.m_aMatrix[3];
					reach = m_fApart * 2;
				}

				float angle = m_Rnd.RandFloatXY(0, Math.PI2);
				float r = reach * Math.Sqrt(m_Rnd.RandFloat01());
				float yaw = m_Rnd.RandFloatXY(0, Math.PI2);
				vector goal = from + Vector(Math.Cos(angle) * r, 0, Math.Sin(angle) * r);
				goal[1] = home[1];
				if (vector.DistanceXZ(goal, home) > m_fRadius || IsCrowded(places, goal))
					continue;

				GZ_BatPlace spot = new GZ_BatPlace();
				float score;
				if (!TryPlace(home, goal, yaw, spot, score) || score <= bestScore)
					continue;

				bestScore = score;
				best = spot;
			}

			if (best)
				places.Insert(best);
			else if (i == 0)
				return; // no ceiling at all
		}
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsCrowded(notnull array<ref GZ_BatPlace> places, vector goal)
	{
		foreach (GZ_BatPlace place : places)
		{
			if (vector.DistanceXZ(place.m_aMatrix[3], goal) < m_fApart)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Ceiling above goal: high enough, even enough and not too steep. The higher and the more even, the better
	protected bool TryPlace(vector home, vector goal, float yaw, notnull GZ_BatPlace spot, out float score)
	{
		vector hit;
		vector normal;
		// not through a wall into the next room
		if (vector.DistanceSq(home, goal) > 0.0001 && Trace(home, goal + (goal - home).Normalized() * m_fHalfWidth, hit, normal))
			return false;

		vector middle;
		if (!Trace(goal, goal + vector.Up * m_fCeiling, middle, normal) || -normal[1] < Math.Cos(m_fSlope * Math.DEG2RAD))
			return false;

		vector floor;
		if (Trace(middle - vector.Up * 0.05, middle - vector.Up * (m_fClearance + 0.1), floor, normal) && middle[1] - floor[1] < m_fClearance)
			return false;

		// eight points around: they give the slope of the ceiling and show bumps
		float height[8];
		for (int i = 0; i < 8; i++)
		{
			vector edge = middle + Vector(Math.Cos(i * STEP), 0, Math.Sin(i * STEP)) * m_fHalfWidth;
			edge[1] = middle[1] - 0.35;
			if (!Trace(edge, edge + vector.Up * 0.7, hit, normal))
				return false;

			height[i] = hit[1] - middle[1];
		}

		float slopeX = (height[0] - height[4]) / (2 * m_fHalfWidth);
		float slopeZ = (height[2] - height[6]) / (2 * m_fHalfWidth);
		// a hanging body follows gravity, the group only leans half as much as the rock
		vector up = Vector(-slopeX * 0.5, 1, -slopeZ * 0.5);
		up.Normalize();
		float top = 0;
		float low = 0;
		for (int i = 0; i < 8; i++)
		{
			float gap = height[i] - (slopeX * 0.5 * Math.Cos(i * STEP) + slopeZ * 0.5 * Math.Sin(i * STEP)) * m_fHalfWidth;
			top = Math.Max(top, gap);
			low = Math.Min(low, gap);
		}

		if (top - low > DEEP)
			return false;

		// no feet in the air: the group goes up to the highest point
		spot.m_aMatrix[3] = middle + vector.Up * top;
		vector ahead = Vector(Math.Cos(yaw), 0, Math.Sin(yaw));
		ahead = ahead - up * vector.Dot(ahead, up);
		ahead.Normalize();
		vector matrix[4];
		Math3D.DirectionAndUpMatrix(ahead, up, matrix);
		for (int i = 0; i < 3; i++)
		{
			spot.m_aMatrix[i] = matrix[i];
		}

		score = (middle[1] - home[1]) * 0.5 - (top - low) * 20;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Trace(vector from, vector to, out vector hit, out vector normal)
	{
		m_Trace.Start = from;
		m_Trace.End = to;
		m_Trace.Flags = TraceFlags.ENTS | TraceFlags.WORLD;
		m_Trace.LayerMask = EPhysicsLayerDefs.Projectile;
		float part = GetWorld().TraceMove(m_Trace, null);
		if (part >= 1)
			return false;

		hit = vector.Lerp(from, to, part);
		normal = m_Trace.TraceNorm;
		return true;
	}

#ifdef WORKBENCH
	protected ref array<vector> m_aShown = {};
	protected vector m_vShownAt = "0 -10000 0";
	protected float m_fShownAge;

	//------------------------------------------------------------------------------------------------
	override int _WB_GetAfterWorldUpdateSpecs(IEntitySource src)
	{
		return EEntityFrameUpdateSpecs.CALL_WHEN_ENTITY_SELECTED;
	}

	//------------------------------------------------------------------------------------------------
	//! In the editor, while the roost is selected: a line up to the ceiling and a ball at every place where a group will hang
	override void _WB_AfterWorldUpdate(float timeSlice)
	{
		super._WB_AfterWorldUpdate(timeSlice);
		m_fShownAge += timeSlice;
		if (m_vShownAt != GetOrigin() || m_fShownAge > 3)
		{
			m_vShownAt = GetOrigin();
			m_fShownAge = 0;
			m_aShown.Clear();
			array<ref GZ_BatPlace> places = {};
			FindPlaces(places);
			foreach (GZ_BatPlace place : places)
			{
				m_aShown.Insert(place.m_aMatrix[3]);
			}
		}

		int color = ARGB(255, 170, 120, 255);
		if (m_aShown.IsEmpty())
			Shape.CreateSphere(ARGB(255, 255, 40, 40), ShapeFlags.ONCE | ShapeFlags.NOZBUFFER | ShapeFlags.WIREFRAME, GetOrigin(), 0.2);

		foreach (vector shown : m_aShown)
		{
			Shape.CreateSphere(color, ShapeFlags.ONCE | ShapeFlags.WIREFRAME, shown - vector.Up * 0.05, Math.Max(m_fHalfWidth, 0.04));
			Shape.CreateLine(color, ShapeFlags.ONCE, GetOrigin(), shown);
		}
	}
#endif
}
