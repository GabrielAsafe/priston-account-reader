using System.Globalization;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.DependencyInjection;
using PristonTale.Contracts.Characters;
using PristonTale.Persistence.Abstractions.Accounts;
using PristonTale.Persistence.Abstractions.Characters;
using PristonTale.Persistence.Abstractions.Security;
using PristonTale.Persistence.Abstractions.WorldData;
using PristonTale.Persistence.Abstractions.Warehouses;
using PristonTale.Simulation.Characters;
using PristonTale.Simulation.Items;
using PristonTale.Simulation.Items.Aging;
using PristonTale.Simulation.Progression;
using PristonTale.Simulation.World.Npcs;

// Migration-only adapter. Run through stage.py on an offline SQLite copy.
internal static class UniversalImport
{
    private static readonly JsonSerializerOptions Json = new() { PropertyNameCaseInsensitive = true, WriteIndented = true };
    private sealed record Input(string Schema, Character[] Characters, Warehouse? Warehouse);
    private sealed record Character(string Name, int JobCode, int Level, long Gold, SourceItem[] Items);
    private sealed record Warehouse(long? Gold, SourceItem[] Items, bool Complete);
    private sealed record SourceItem(string Id, string? Code, string? LegacyKey, string? Name, int? Count, int? RawCount, uint? SpecMask, int? Aging, bool AgingConfirmed, int? AgingCandidate, bool Mirror, bool Partial);
    private sealed record Override(string Key, int? Count = null, int? Aging = null, int? SpecClass = null);
    private sealed record Decision(string Id, string? SourceCode, string? SourceName, string? Key, string Status, string Detail, int? Count = null, int? Aging = null, string? Destination = null, uint? JobSpecMask = null, int? RequestedSpecClass = null);
    private static string Fold(string? s) => string.Concat((s ?? "").Normalize(NormalizationForm.FormD).Where(c => CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark && char.IsLetterOrDigit(c))).ToUpperInvariant();
    private static short Tier(int level) => (short)new[] {20, 40, 60, 80}.Count(n => level >= n);
    public static async Task<int> Run(List<string> a, IServiceProvider provider, IAccountRepository accounts, ICharacterRepository characters, CharacterClassRegistry classes)
    {
        if (a.Count != 5 || a[1] is not ("plan" or "apply")) throw new ArgumentException("import-universal plan|apply <backup.json> <new-user> <mapping.json>");
        // Require explicit staging marker even if directly invoked. The Python wrapper creates a fresh copy.
        if (Environment.GetEnvironmentVariable("PRISTON_IMPORT_STAGE") != "1") throw new InvalidOperationException("Use stage.py with a separate database copy.");
        var input = JsonSerializer.Deserialize<Input>(File.ReadAllText(a[2]), Json) ?? throw new InvalidDataException("empty input");
        var map = JsonSerializer.Deserialize<Dictionary<string, Override>>(File.ReadAllText(a[4]), Json) ?? throw new InvalidDataException("empty map");
        if (input.Schema != "priston.universal/1" || input.Characters.Length is < 1 or > 6) throw new InvalidDataException("schema/characters");
        if (input.Characters.Select(c => c.Name).Distinct(StringComparer.OrdinalIgnoreCase).Count() != input.Characters.Length) throw new InvalidDataException("duplicate characters");
        if (await accounts.FindByUserIdAsync(a[3]) is not null) throw new InvalidOperationException("destination account exists; refusing merge");
        var repo = provider.GetRequiredService<IWorldDataRepository>();
        var records = await repo.GetAllItemTemplatesAsync("pt-BR");
        var defs = WorldDataFactory.ToItemDefinitions(records);
        var english = WorldDataFactory.ToItemDefinitions(await repo.GetAllItemTemplatesAsync("en")).ToDictionary(d => d.CatalogKey, StringComparer.OrdinalIgnoreCase);
        var catalog = new ItemCatalog(defs, WorldDataFactory.ToQuestVariantDefinitions(records), WorldDataFactory.ToNamedUniqueDefinitions(records), WorldDataFactory.ToItemSets(await repo.GetAllItemSetsAsync()));
        var byKey = defs.ToDictionary(d => d.CatalogKey, StringComparer.OrdinalIgnoreCase);
        if (byKey.Count == 0) throw new InvalidOperationException("empty destination catalog; run WorldImport first");
        var decisions = new List<Decision>();
        var ready = new List<(Character Src, PlayerCharacter Live)>();
        var ids = new HashSet<string>(StringComparer.Ordinal);
        var allowPartial = Environment.GetEnvironmentVariable("PRISTON_ALLOW_PARTIAL") == "1";
        var allowCandidates = Environment.GetEnvironmentVariable("PRISTON_ACCEPT_CANDIDATES") == "1";
        var allowBest = Environment.GetEnvironmentVariable("PRISTON_ACCEPT_RECREATED_STATS") == "1";
        var allowRaw = Environment.GetEnvironmentVariable("PRISTON_ACCEPT_RAW_COUNTS") == "1";
        var all = input.Characters.SelectMany(c => c.Items).Concat(input.Warehouse?.Items ?? []).ToArray();
        if (all.Length > 2000 || all.Any(i => string.IsNullOrWhiteSpace(i.Id) || !ids.Add(i.Id))) throw new InvalidDataException("invalid item identities/count");
        var overflow = Environment.GetEnvironmentVariable("PRISTON_OVERFLOW_TO_WAREHOUSE") == "1";
        // Give source warehouse items priority over relocated bag items.
        WarehouseStorage? storage = null;
        if (input.Warehouse is { } wh)
        {
            storage = new WarehouseStorage(1, wh.Gold ?? 0);
            if (!wh.Complete) decisions.Add(new("warehouse:coverage",null,null,null,"unresolved","source warehouse incomplete"));
            if (wh.Gold is null) decisions.Add(new("warehouse:gold",null,null,null,"unresolved","source gold unknown; staged value zero only if partial accepted"));
            foreach (var i in wh.Items) Recreate(i, null, storage);
        }
        else if (overflow) storage = new WarehouseStorage(1, 0);
        foreach (var c in input.Characters)
        {
            if (!CharacterNames.IsValidLength(c.Name) || await characters.NameExistsAsync(c.Name) || !Enum.IsDefined((PlayerClass)c.JobCode) || c.Level < 1 || c.Level > ExperienceTable.MaximumLevel || c.Gold < 0) throw new InvalidDataException($"invalid or existing character {c.Name}");
            var live = classes.CreatePlayer((PlayerClass)c.JobCode, c.Name, 1);
            live.RestoreProgress(0, c.Gold, tier: Tier(c.Level));
            live.AwardExperience(ExperienceTable.ForLevel(c.Level));
            if (live.Level != c.Level) throw new InvalidOperationException("level mismatch");
            live.RestoreStarterGifts(StarterGifts.Count);
            foreach (var i in c.Items) Recreate(i, live, overflow ? storage : null);
            // HiddenBag changes need not invalidate derived stats on their own.
            live.TouchInventory();
            if (CarriedWeight.IsOverweight(live)) throw new InvalidOperationException("import produced overweight character");
            live.Life = live.MaxLife;
            live.Mana = live.MaxMana;
            live.Stamina = live.MaxStamina;
            ready.Add((c, live));
        }
        var blocked = decisions.Count(d => d.Status != "ready");
        Console.WriteLine(JsonSerializer.Serialize(new {
            mode=a[1], reportVersion=2, catalogCount=byKey.Count, blocked,
            characters=ready.Select(x => new {x.Src.Name,x.Live.Level,x.Live.Tier,x.Live.StatPoints,x.Live.SkillPoints,x.Live.EliteSkillPoints,x.Live.Money,
                x.Live.CarriedWeight, x.Live.Derived.MaxWeight, x.Live.Life, x.Live.MaxLife, x.Live.Mana, x.Live.MaxMana, x.Live.Stamina, x.Live.MaxStamina}),
            warehouse=storage is null ? null : new {storage.Count,storage.Weight,storage.Money,WarehouseStorage.MaxItems,WarehouseStorage.MaxWeight},
            relocated=decisions.Count(d=>d.Destination=="overflow-warehouse"), decisions},Json));
        if (a[1]=="plan") return 0;
        if (!allowBest || (blocked>0 && !allowPartial)) throw new InvalidOperationException("review plan; recreated stats and any omissions require explicit acceptance");
        var password = Console.In.ReadLine();
        if (string.IsNullOrWhiteSpace(password)) throw new InvalidDataException("new password required on stdin");
        var account = await accounts.CreateAsync(a[3], PasswordHasher.Hash(password));
        CharacterRecord? first = null;
        short slot=0;
        foreach (var (c,live) in ready)
        {
            var town=DeathPenalty.TownField((PlayerClass)c.JobCode);
            var starter=CharacterRecordFactory.NewStarter(classes,account.Id,c.Name,slot++,(PlayerClass)c.JobCode,town,level:c.Level);
            var record=CharacterRecordFactory.FromLiveSession(starter,live,town,System.Numerics.Vector3.Zero);
            // Native codec must be able to restore all items before a character is written.
            var attrs = new CharacterAttributes(record.Strength, record.Spirit, record.Talent, record.Agility, record.Health);
            var verify = new PlayerCharacter(classes.Get((PlayerClass)c.JobCode), record.Name, record.Level, attrs);
            CharacterStateCodec.Restore(verify,record,catalog);
            verify.TouchInventory();
            if (CarriedWeight.IsOverweight(verify) || verify.CarriedWeight != live.CarriedWeight ||
                verify.StatPoints != live.StatPoints || verify.SkillPoints != live.SkillPoints || verify.EliteSkillPoints != live.EliteSkillPoints ||
                !verify.OwnedItems().Select(i=>i.InstanceId).OrderBy(id=>id).SequenceEqual(live.OwnedItems().Select(i=>i.InstanceId).OrderBy(id=>id)))
                throw new InvalidOperationException("character roundtrip mismatch");
            var saved=await characters.CreateAsync(record); first ??= saved;
        }
        if (storage is not null && first is not null)
        {
            var w=WarehouseStateCodec.Capture(account.Id,storage);
            _=WarehouseStateCodec.Restore(w,catalog);
            if (!await provider.GetRequiredService<IWarehouseRepository>().SaveWithCharacterAsync(first,w,0)) throw new InvalidOperationException("warehouse save refused");
        }
        Console.WriteLine("Imported into staging database only; account has normal player permissions.");
        return 0;

        void Recreate(SourceItem i, PlayerCharacter? live, WarehouseStorage? store)
        {
            void Report(string status,string detail,string? key=null,int? count=null,int? aging=null,string? destination=null,uint? jobSpecMask=null,int? requestedSpecClass=null) => decisions.Add(new(i.Id,i.Code,i.Name,key,status,detail,count,aging,destination,jobSpecMask,requestedSpecClass));
            if (i.Mirror || i.Partial) { Report("unresolved", "possible duplicate or incomplete source record"); return; }
            map.TryGetValue(i.Id,out var ov); if (ov is null && i.Code is not null) map.TryGetValue(i.Code,out ov);
            var key=ov?.Key ?? i.LegacyKey;
            var sameName=string.IsNullOrEmpty(Fold(i.Name)) ? "" : string.Join(",", defs.Where(d=>Fold(d.Name)==Fold(i.Name) || (english.TryGetValue(d.CatalogKey,out var e) && Fold(e.Name)==Fold(i.Name))).Select(d=>d.CatalogKey).Take(12));
            if (key is null || !byKey.TryGetValue(key,out var def)) { Report("unresolved","no regular destination definition; supply explicit mapping; name matches: "+sameName,key); return; }
            if (ov is null && (string.IsNullOrEmpty(Fold(i.Name)) || (Fold(def.Name)!=Fold(i.Name) && (!english.TryGetValue(key,out var en) || Fold(en.Name)!=Fold(i.Name))))) { Report("unresolved","legacy candidate name mismatch; review destination key and provide explicit mapping; name matches: "+sameName,key); return; }
            var count=ov?.Count ?? i.Count ?? (def.IsStackable ? (allowRaw && i.RawCount is >0 ? i.RawCount.Value : 0) : 1);
            if (count is <1 or >10000 || (!def.IsStackable && count!=1)) { Report("unresolved","quantity not supported or unknown",key); return; }
            var age=ov?.Aging ?? (i.AgingConfirmed ? i.Aging : null) ?? (allowCandidates ? i.AgingCandidate : null) ?? 0;
            if (age<0 || age>AgingRules.MaxLevel || (i.AgingCandidate is >0 && age==0)) { Report("unresolved","aging not accepted or exceeds limit",key); return; }
            // Legacy fields are overloaded on non-equipment. Convert only visually corroborated source class masks.
            var srcSpec=ov?.SpecClass ?? (def.IsEquippable ? i.SpecMask switch { 0 or null => 0, 262144 => 7, 3 => 4, _ => -1 } : 0);
            if (srcSpec<0 || (srcSpec>0 && !Enum.IsDefined((PlayerClass)srcSpec))) { Report("unresolved","source specialization not mapped; set specClass explicitly",key); return; }
            var spec=srcSpec==0 ? 0u : (uint)JobBits.Of((PlayerClass)srcSpec);
            if (spec!=0 && !ItemRoller.CanTakeSpec(def,spec)) { Report("unresolved","source specialization unavailable",key); return; }
            var copies=new List<ItemInstance>();
            for (var left=count;left>0;)
            {
                var n=Math.Min(left,def.MaxStack); if(n<1) throw new InvalidDataException("invalid MaxStack"); left-=n;
                var item=ItemRoller.CreatePerfect(def,n,spec);
                if (age>0 && !AgingRules.Ageable(item)) { Report("unresolved","destination refuses aging",key);return; }
                for(var level=0;level<age;level++) AgingRules.LevelUp(item,AgingStone.None);
                if(item.UpgradeLevel!=age) throw new InvalidOperationException("aging mismatch");
                if (spec != 0 && item.JobSpecMask != spec) { Report("unresolved","native specialization differs from requested class",key); return; }
                copies.Add(item);
            }
            // A record is indivisible: do not split it between character and warehouse.
            var weight = copies.Sum(item => (long)CarriedWeight.Of(item));
            var actualMask = copies[0].JobSpecMask;
            if (copies.Any(item => item.JobSpecMask != actualMask)) throw new InvalidOperationException("inconsistent native specialization");
            bool TryPlaceRecord(PlayerCharacter? owner, WarehouseStorage? warehouse)
            {
                var placed = new List<(Inventory Grid, Guid Id)>();
                foreach (var item in copies)
                {
                    Inventory? grid = null;
                    if (owner is not null)
                    {
                        if (owner.Inventory.TryPlaceFirstFree(item)) grid = owner.Inventory;
                        else if (owner.HiddenBag.TryPlaceFirstFree(item)) grid = owner.HiddenBag;
                    }
                    else if (warehouse is not null && (live is null ? WarehouseStorage.CanStore(def.Kind,def.CatalogKey) : WarehouseStorage.CanStore(live,item)) &&
                        warehouse.Count < WarehouseStorage.MaxItems && warehouse.Weight + (long)CarriedWeight.Of(item) <= WarehouseStorage.MaxWeight &&
                        warehouse.Grid.TryPlaceFirstFree(item)) grid = warehouse.Grid;
                    if (grid is null)
                    {
                        foreach (var (g,id) in placed) g.RemoveAt(g.Find(id));
                        owner?.TouchInventory();
                        return false;
                    }
                    placed.Add((grid,item.InstanceId));
                }
                owner?.TouchInventory();
                return true;
            }
            const string recreated = "recreated using native perfect roll; original stats/mixing not copied; unconfirmed aging defaults to zero";
            if (live is null)
            {
                if (TryPlaceRecord(null,store)) Report("ready",recreated,key,count,age,"warehouse",actualMask,srcSpec);
                else Report("unresolved","no legal warehouse space/weight for complete record",key);
                return;
            }
            var fitsWeight = CarriedWeight.Of(live) + weight <= live.Derived.MaxWeight;
            if (fitsWeight && TryPlaceRecord(live,null))
            {
                Report("ready",recreated,key,count,age,"character",actualMask,srcSpec);
                return;
            }
            // Only the explicitly selected overflow policy permits changing source ownership location.
            if (store is not null && TryPlaceRecord(null,store))
            {
                Report("ready",recreated + "; relocated from character to warehouse",key,count,age,"overflow-warehouse",actualMask,srcSpec);
                return;
            }
            Report("unresolved",fitsWeight ? "no legal bag space for complete record (warehouse unavailable or full)" :
                "character weight limit exceeded (warehouse unavailable or full); preserve source record",key);
        }
    }
}
